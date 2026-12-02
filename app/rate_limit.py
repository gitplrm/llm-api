"""
Rate limit por IP, usando slowapi.

O "Limiter" identifica cada cliente pelo endereço IP e conta quantas
requisições ele fez no último minuto.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings

# key_func define COMO identificamos o cliente: aqui, pelo IP.
limiter = Limiter(key_func=get_remote_address)


def current_limit() -> str:
    """Monta o texto do limite (ex: '10/minute') a partir do .env."""
    return f"{get_settings().rate_limit_per_minute}/minute"
