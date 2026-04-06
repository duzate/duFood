# ── Dockerfile para Lambda (Custom Runtime via Web Adapter) ──────────────────

# Usamos uma imagem base leve e estável do Python
FROM python:3.12-slim

# Definimos o diretório de trabalho
WORKDIR /var/task

# CONCEITO: AWS Lambda Web Adapter (LWA)
# O LWA permite que qualquer servidor HTTP (como Uvicorn) rode na Lambda
# sem precisar mudar o código para o formato de eventos da AWS.
# Copiamos o binário do adaptador da imagem oficial para /opt/extensions/
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.8.4 /lambda-adapter /opt/extensions/lambda-adapter

# Instalação de dependências do sistema se necessário (ex: git, build-essential)
# Para este projeto, o slim é suficiente.
RUN apt-get update && apt-get install -y --no-install-recommends \
    zip \
    && rm -rf /var/lib/apt/lists/*

# Copiamos os arquivos de requisitos primeiro para aproveitar o cache de layers do Docker
COPY api/requirements-lambda.txt .
RUN pip install --no-cache-dir -r requirements-lambda.txt

# Copiamos o código da aplicação e o script de inicialização
COPY api/ ./api/
COPY run.sh .

# Garante que o script é executável
RUN chmod +x run.sh

# Configurações de ambiente para o Web Adapter
# Ele rodará o processo em multi-threads e suportará Streaming de resposta
ENV PORT=8000
ENV AWS_LWA_INVOKE_MODE=RESPONSE_STREAM
ENV AWS_LAMBDA_EXEC_WRAPPER=/opt/bootstrap

# Comando de entrada
# O LWA ignorará o ENTRYPOINT/CMD da Lambda e rodará o que for definido aqui ou via wrapper
CMD ["./run.sh"]
