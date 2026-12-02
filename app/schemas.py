"""
Schemas (contratos) da API, definidos com Pydantic.

Pydantic valida os dados ANTES de qualquer lógica rodar. Se o cliente mandar
algo inválido, a API responde com erro 422 sem gastar nenhum token.
"""
from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    """O que o cliente envia."""

    # "..." significa obrigatório. Os limites evitam perguntas vazias ou gigantes.
    question: str = Field(..., min_length=1, max_length=2000,
                          description="Pergunta do usuário")

    # Parâmetros opcionais, com valores padrão e limites seguros.
    temperature: float = Field(0.7, ge=0.0, le=2.0,
                               description="Criatividade: 0 = previsível, 2 = muito criativo")
    max_tokens: int = Field(1024, ge=1, le=4096,
                            description="Limite de tokens na resposta (controla o custo)")


class UsageInfo(BaseModel):
    """Metadados de consumo da requisição."""

    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float


class AskResponse(BaseModel):
    """O que a API devolve."""

    answer: str
    model_used: str          # qual modelo realmente respondeu
    used_fallback: bool      # True se o modelo principal falhou e usamos o reserva
    latency_ms: int          # tempo total da requisição
    usage: UsageInfo
