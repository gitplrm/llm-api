import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.logging_config import setup_logging
from app.rate_limit import limiter
from app.routes import router

setup_logging()  # precisa rodar antes de qualquer outro log
logger = logging.getLogger(__name__)

app = FastAPI(
    title="API de LLM com Tratamento de Erros e Controle de Custos",
    version="0.4.0",
)

# O slowapi exige que o limiter fique guardado no "state" do app.
app.state.limiter = limiter
app.include_router(router)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """Resposta amigável (e registrada em log) quando o IP passa do limite."""
    logger.warning("rate_limit_exceeded", extra={"fields": {
        "client_ip": request.client.host if request.client else "unknown",
        "path": request.url.path,
        "limit": str(exc.detail),
    }})
    return JSONResponse(
        status_code=429,
        content={"detail": "Muitas requisições. Aguarde um minuto e tente novamente."},
        headers={"Retry-After": "60"},
    )


@app.get("/health")
def health():
    """Endpoint simples para checar se a API está no ar."""
    return {"status": "ok"}
