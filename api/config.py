import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    aws_region: str = ""
    s3_bucket: str = ""
    vector_bucket_name: str = ""
    vector_index_name: str = ""
    bedrock_model_id: str = ""
    llm_model_id: str = ""
    llm_max_tokens: int = 1024
    output_dimension: int = 1024
    top_k_default: int = 3
    max_rows: int = 1000

    def __post_init__(self):
        # Carrega do ambiente se não foi passado via construtor
        self.aws_region = self.aws_region or os.getenv("CUSTOM_AWS_REGION", os.getenv("AWS_REGION", ""))
        self.s3_bucket = self.s3_bucket or os.getenv("S3_BUCKET", "")
        self.vector_bucket_name = self.vector_bucket_name or os.getenv("VECTOR_BUCKET_NAME", "")
        self.vector_index_name = self.vector_index_name or os.getenv("VECTOR_INDEX_NAME", "")
        self.bedrock_model_id = self.bedrock_model_id or os.getenv("BEDROCK_MODEL_ID", "")
        self.llm_model_id = self.llm_model_id or os.getenv("LLM_MODEL_ID", "")

        # Converte tipos se vierem como string (do os.getenv)
        self.llm_max_tokens = int(os.getenv("LLM_MAX_TOKENS", self.llm_max_tokens))
        self.output_dimension = int(os.getenv("OUTPUT_DIMENSION", self.output_dimension))
        self.top_k_default = int(os.getenv("TOP_K_DEFAULT", self.top_k_default))
        self.max_rows = int(os.getenv("MAX_ROWS", self.max_rows))

        # Validação de campos obrigatórios
        if not self.aws_region:
            raise ValueError("Variavel obrigatoria ausente: AWS_REGION")
        if not self.s3_bucket:
            raise ValueError("Variavel obrigatoria ausente: S3_BUCKET")

        # Aplica prefixo us. se necessário
        self.bedrock_model_id = self._prefix_model_id(self.bedrock_model_id)
        self.llm_model_id = self._prefix_model_id(self.llm_model_id)

    def _prefix_model_id(self, model_id: str) -> str:
        if not model_id:
            return ""
        if model_id.startswith("amazon.") or model_id.startswith("us."):
            return model_id
        if any(m in model_id for m in ["anthropic", "cohere"]):
            return f"us.{model_id}"
        return model_id


def get_settings() -> Settings:
    """Provedor de configurações para o FastAPI Depends."""
    try:
        return Settings()
    except Exception as e:
        # Log detalhado no CloudWatch para debugar o erro 500
        print(f"!!! CRITICAL ERROR AT BOOT: {str(e)}")
        import os
        print(f"!!! ENV VARS: {list(os.environ.keys())}")
        raise

