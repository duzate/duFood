# Imagem base do Python para AWS Lambda
FROM public.ecr.aws/lambda/python:3.12

# Copia os requisitos
COPY requirements.txt ${LAMBDA_TASK_ROOT}

# Instala as dependências diretamente no ambiente da Lambda
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código da aplicação (pasta api) para dentro do diretório de tarefa
COPY api/ ${LAMBDA_TASK_ROOT}/api/

# Configura o Handler (Mangum vindo do main.py)
CMD [ "api.main.handler" ]
