# Imagem base: Python 3.13 em versão "slim" (menor, sem extras desnecessários).
FROM python:3.13-slim

# Evita arquivos .pyc e faz os logs aparecerem em tempo real no terminal.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copiamos o requirements ANTES do código. O Docker guarda cada passo em "cache":
# se você só mudar o código, ele reaproveita a instalação das bibliotecas
# e o build demora segundos em vez de minutos.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Agora sim, o código da aplicação.
COPY app ./app

# Segurança: rodar como usuário comum, não como root.
# O UID 1000 costuma coincidir com o do primeiro usuário no Linux, o que evita
# problemas de permissão ao gravar logs na sua pasta (veja a seção de logs abaixo).
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /app/logs \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Checa a cada 30s se a API responde (usa o nosso /health).
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

# 0.0.0.0 = aceita conexões de fora do contêiner. Com 127.0.0.1, o app
# ficaria acessível só de DENTRO dele, e o curl da sua máquina não conseguiria chegar.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
