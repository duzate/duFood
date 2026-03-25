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
import logging

from mangum import Mangum

from api.main import app

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# CONCEITO: O Mangum wrapa a aplicação FastAPI inteira.
# O API Gateway envia eventos HTTP para o Lambda, e o Mangum
# converte esses eventos em requisições ASGI que o FastAPI processa.
asgi_handler = Mangum(app, lifespan="off")

def handler(event, context):
    try:
        return asgi_handler(event, context)
    except Exception as e:
        # Se o Mangum não conseguir inferir o evento (ex: teste local via console da AWS),
        # logamos o evento para facilitar o debug.
        logger.error(f"Erro ao processar evento com Mangum. Evento recebido: {event}")
        raise e
