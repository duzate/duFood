"""Lambda handler — adapter FastAPI → AWS Lambda.

CONCEITO (Mangum):
    AWS Lambda espera uma função handler(event, context) que recebe
    o evento API Gateway e retorna uma resposta formatada.
    O Mangum é um adapter ASGI que traduz automaticamente entre
    o formato Lambda/API Gateway e o formato ASGI do FastAPI.

    Isso permite usar a mesma aplicação FastAPI localmente (uvicorn)
    e em produção (Lambda) sem alterações no código da API.

Uso:
    - Local: uvicorn api.main:app --port 8000
    - Lambda: handler = Mangum(app)
"""
from mangum import Mangum

from api.main import app

# CONCEITO: O Mangum wrapa a aplicação FastAPI inteira.
# O API Gateway envia eventos HTTP para o Lambda, e o Mangum
# converte esses eventos em requisições ASGI que o FastAPI processa.
handler = Mangum(app, lifespan="off")
