"""
Cliente do LLM: toda a lógica de resiliência mora aqui.

Camadas de proteção, de dentro para fora:
  1. Timeout  -> não esperamos para sempre por uma resposta.
  2. Retry    -> em falhas TEMPORÁRIAS, tentamos de novo com espera crescente.
  3. Fallback -> se o modelo principal esgotar as tentativas, usamos o reserva.
  4. Erro controlado -> se tudo falhar, levantamos LLMUnavailableError.
"""
import logging
import time
from dataclasses import dataclass
from functools import lru_cache

from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    Groq,
    InternalServerError,
    RateLimitError,
)
from tenacity import (
    Retrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings

logger = logging.getLogger(__name__)

# Erros que valem a pena tentar de novo (são temporários por natureza).
TRANSIENT_ERRORS = (
    APITimeoutError,      # demorou demais
    APIConnectionError,   # problema de rede
    RateLimitError,       # erro 429: muitas requisições
    InternalServerError,  # erro 5xx: problema do lado do servidor
)

# Quantas tentativas fazemos no modelo reserva (menos que no principal).
FALLBACK_ATTEMPTS = 2


class LLMUnavailableError(Exception):
    """Levantado quando o modelo principal E o fallback falharam."""


@dataclass
class LLMResult:
    """O que o cliente devolve para quem o chamou (a rota)."""
    answer: str
    model_used: str
    used_fallback: bool
    input_tokens: int
    output_tokens: int
    latency_ms: int


@lru_cache
def _get_client() -> Groq:
    """Cria o cliente do Groq uma única vez e o reaproveita."""
    settings = get_settings()
    return Groq(
        api_key=settings.groq_api_key,
        timeout=settings.request_timeout_seconds,  # 1) TIMEOUT configurável
        max_retries=0,  # desliga o retry interno do SDK: quem manda aqui somos nós
    )


def _call_model(model: str, question: str, temperature: float, max_tokens: int):
    """Faz UMA chamada ao modelo (sem retry). Devolve (resposta, tokens_in, tokens_out)."""
    response = _get_client().chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": question}],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    # "or ''" protege caso o modelo devolva conteúdo vazio (None).
    answer = response.choices[0].message.content or ""
    return answer, response.usage.prompt_tokens, response.usage.completion_tokens


def _call_with_retry(model: str, question: str, temperature: float,
                     max_tokens: int, attempts: int):
    """Chama o modelo com RETRY e backoff exponencial (via tenacity)."""
    retrying = Retrying(
        stop=stop_after_attempt(attempts),                  # número TOTAL de tentativas
        wait=wait_exponential(multiplier=1, min=1, max=8),  # espera 1s, 2s, 4s... (máx. 8s)
        retry=retry_if_exception_type(TRANSIENT_ERRORS),    # só repete erros temporários
        before_sleep=before_sleep_log(logger, logging.WARNING),  # loga cada nova tentativa
        reraise=True,  # após esgotar, relança o erro ORIGINAL (mais fácil de entender)
    )
    return retrying(_call_model, model, question, temperature, max_tokens)


def ask_llm(question: str, temperature: float, max_tokens: int) -> LLMResult:
    """Ponto de entrada: pergunta ao LLM aplicando timeout, retry e fallback."""
    settings = get_settings()
    start = time.perf_counter()

    try:
        # Tentativa com o modelo PRINCIPAL
        answer, tokens_in, tokens_out = _call_with_retry(
            settings.primary_model, question, temperature, max_tokens,
            attempts=settings.max_retries,
        )
        model_used, used_fallback = settings.primary_model, False

    except APIError as primary_error:
        # 3) FALLBACK: o principal falhou (esgotou retries ou erro permanente)
        logger.warning(
            "Modelo principal '%s' falhou (%s). Acionando fallback '%s'.",
            settings.primary_model, type(primary_error).__name__, settings.fallback_model,
        )
        try:
            answer, tokens_in, tokens_out = _call_with_retry(
                settings.fallback_model, question, temperature, max_tokens,
                attempts=FALLBACK_ATTEMPTS,
            )
            model_used, used_fallback = settings.fallback_model, True

        except APIError as fallback_error:
            # 4) Nada funcionou: erro controlado, nunca um crash feio.
            logger.error("Fallback '%s' também falhou (%s).",
                         settings.fallback_model, type(fallback_error).__name__)
            raise LLMUnavailableError("Nenhum modelo disponível no momento.") from fallback_error

    latency_ms = int((time.perf_counter() - start) * 1000)
    return LLMResult(answer, model_used, used_fallback, tokens_in, tokens_out, latency_ms)
