"""
Configurações da aplicação.

Em vez de espalhar "números mágicos" (timeout, nome do modelo, etc.) pelo
código, concentramos tudo aqui. Os valores vêm do arquivo .env.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Sem valor padrão: se faltar no .env, o app NÃO inicia (falha cedo e com clareza).
    groq_api_key: str

    # Modelos: o principal e o de reserva (fallback).
    primary_model: str = "openai/gpt-oss-120b"
    fallback_model: str = "openai/gpt-oss-20b"

    # Resiliência
    request_timeout_seconds: float = 15.0  # tempo máximo de espera por chamada
    max_retries: int = 3                   # tentativas no modelo principal

    # Segurança
    rate_limit_per_minute: int = 10        # requisições por minuto, por IP

    # Diz onde ler o .env. "extra=ignore" ignora variáveis que não declaramos.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Cria as configurações uma única vez e reaproveita nas próximas chamadas."""
    return Settings()
