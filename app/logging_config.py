"""
Configuração do log estruturado (uma linha JSON por evento).

O log vai para DOIS lugares:
  - terminal (para você acompanhar ao vivo)
  - arquivo logs/app.log (histórico; gira automaticamente ao atingir 5 MB)
"""
import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler


class JsonFormatter(logging.Formatter):
    """Transforma cada registro de log em uma linha JSON."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Campos extras: quem loga passa extra={"fields": {...}} e eles entram no JSON.
        extra_fields = getattr(record, "fields", None)
        if extra_fields:
            entry.update(extra_fields)

        # Se houve uma exceção, inclui o rastreamento do erro.
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(entry, ensure_ascii=False)


def setup_logging(log_dir: str = "logs") -> None:
    """Configura o logging do projeto inteiro. Chamar UMA vez, na inicialização."""
    os.makedirs(log_dir, exist_ok=True)  # cria a pasta logs/ se não existir
    formatter = JsonFormatter()

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        os.path.join(log_dir, "app.log"),
        maxBytes=5_000_000,   # ao chegar em ~5 MB, começa um arquivo novo
        backupCount=3,        # guarda até 3 arquivos antigos
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()  # evita logs duplicados ao recarregar com --reload
    root.addHandler(console_handler)
    root.addHandler(file_handler)

    # A biblioteca httpx (usada pelo SDK) loga cada chamada em nível INFO: ruído demais.
    logging.getLogger("httpx").setLevel(logging.WARNING)
