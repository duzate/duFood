#!/bin/bash
# Script de entrada para AWS Lambda Web Adapter
# Ele inicia o uvicorn na porta 8000 (ou na porta definida pela variável PORT)

# Garante que o diretório atual está no PYTHONPATH
export PYTHONPATH=$PYTHONPATH:.

# Inicia o uvicorn
exec python3 -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1
