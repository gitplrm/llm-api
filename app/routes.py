"""
Rotas (endpoints). A rota continua enxuta: pede a resposta ao llm_client,
calcula o custo e registra o log. Nada de retry ou fallback aqui.
"""
import logging
import uuid

from fastapi import APIRouter, HTTPException, Request

from app.cost import calculate_cost
from app.llm_client import LLMUnavailableError, ask_llm
from app.schemas import AskRequest, AskResponse, UsageInfo
from app.rate_limit import current_limit, limiter

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/ask", response_model=AskResponse)
@limiter.limit(current_limit)
def ask(request: Request, body: AskRequest):
    request_id = uuid.uuid4().hex[:8]

    try:
        result = ask_llm(body.question, body.temperature, body.max_tokens)
    except LLMUnavailableError:
        logger.error("request_failed", extra={"fields": {
            "request_id": request_id,
            "reason": "all_models_unavailable",
        }})
        raise HTTPException(
            status_code=503,
            detail="O serviço de IA está temporariamente indisponível. Tente novamente em instantes.",
            headers={"Retry-After": "30"},
        )

    total_tokens = result.input_tokens + result.output_tokens
    cost = calculate_cost(result.model_used, result.input_tokens, result.output_tokens)

    # Log estruturado: UMA linha JSON por requisição, com tudo que importa.
    # Repare: NÃO registramos o texto da pergunta (pode conter dados pessoais),
    # apenas o tamanho dela.
    logger.info("request_completed", extra={"fields": {
        "request_id": request_id,
        "model": result.model_used,
        "used_fallback": result.used_fallback,
        "question_chars": len(body.question),
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "total_tokens": total_tokens,
        "cost_usd": cost,
        "latency_ms": result.latency_ms,
    }})

    return AskResponse(
        answer=result.answer,
        model_used=result.model_used,
        used_fallback=result.used_fallback,
        latency_ms=result.latency_ms,
        usage=UsageInfo(
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=cost,
        ),
    )
