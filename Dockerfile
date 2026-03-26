FROM python:3.11-slim-bookworm

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends iptables gosu \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "fastmcp==2.14.5"

COPY mcpserver.py .
COPY entrypoint.sh .
COPY data/ ./data/

RUN chmod +x entrypoint.sh \
    && useradd -r -u 1001 -s /sbin/nologin mcpuser \
    && chown -R mcpuser:mcpuser /app

# No USER instruction here — entrypoint starts as root, drops itself
EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]
