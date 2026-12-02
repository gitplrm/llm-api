"""
Cálculo do custo estimado de cada requisição.

Os preços ficam isolados aqui, num único lugar: quando o Groq mudar a tabela,
você edita só este arquivo.

⚠️ CONFIRA os valores em https://console.groq.com/docs/models antes de usar.
Os preços abaixo são os que encontramos no Passo 1 (dólares por 1 milhão de tokens).
"""
import logging

logger = logging.getLogger(__name__)

# modelo -> (preço por 1M tokens de ENTRADA, preço por 1M tokens de SAÍDA)
PRICING_PER_MILLION: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.075, 0.30),
}


def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Devolve o custo estimado em dólares (USD)."""
    prices = PRICING_PER_MILLION.get(model)

    if prices is None:
        # Modelo fora da tabela: não derrubamos a requisição, apenas avisamos.
        logger.warning("Preço desconhecido para o modelo '%s'. Custo registrado como 0.", model)
        return 0.0

    input_price, output_price = prices
    cost = (input_tokens * input_price + output_tokens * output_price) / 1_000_000

    # 8 casas decimais: com menos, valores pequenos apareceriam como 0.0000
    return round(cost, 8)
