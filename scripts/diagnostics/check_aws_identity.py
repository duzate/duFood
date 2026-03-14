from __future__ import annotations

import sys
import boto3
from botocore.exceptions import ClientError, NoCredentialsError


def main() -> int:
    """
    Obtém a identidade do chamador AWS usando STS.
    Equivalente a 'aws sts get-caller-identity'.
    """
    print("--- Verificando Identidade AWS ---")
    
    try:
        sts = boto3.client("sts")
        identity = sts.get_caller_identity()
        
        print(f"UserId: {identity.get('UserId')}")
        print(f"Account: {identity.get('Account')}")
        print(f"Arn: {identity.get('Arn')}")
        
        # Verificar região
        session = boto3.Session()
        region = session.region_name
        print(f"Region: {region}")
        
        return 0
        
    except NoCredentialsError:
        print("Erro: Credenciais AWS não encontradas.")
        print("Certifique-se de que configurou AWS_ACCESS_KEY_ID e AWS_SECRET_ACCESS_KEY ou o arquivo ~/.aws/credentials.")
        return 1
    except ClientError as exc:
        print(f"Erro ao obter identidade: {exc}")
        return 1
    except Exception as exc:
        print(f"Erro inesperado: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
