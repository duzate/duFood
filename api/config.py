import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    aws_region: str = os.getenv("AWS_REGION", "")
    s3_bucket: str = os.getenv("S3_BUCKET", "")
    vector_bucket_name: str = os.getenv("VECTOR_BUCKET_NAME", "")
    vector_index_name: str = os.getenv("VECTOR_INDEX_NAME", "")
    bedrock_model_id: str = os.getenv("BEDROCK_MODEL_ID", "")
    llm_model_id: str = os.getenv("LLM_MODEL_ID", "")
    
    llm_max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "1024"))
    output_dimension: int = int(os.getenv("OUTPUT_DIMENSION", "1024"))
    top_k_default: int = int(os.getenv("TOP_K_DEFAULT", "3"))
    max_rows: int = int(os.getenv("MAX_ROWS", "1000"))

    def __post_init__(self):
        # Validação de campos obrigatórios
        if not self.aws_region:
            raise ValueError("Variavel obrigatoria ausente: AWS_REGION")
        if not self.s3_bucket:
            raise ValueError("Variavel obrigatoria ausente: S3_BUCKET")

        # Aplica prefixo us. se necessário (regiões transversais do Bedrock)
        self.bedrock_model_id = self._prefix_model_id(self.bedrock_model_id)
        self.llm_model_id = self._prefix_model_id(self.llm_model_id)

    def _prefix_model_id(self, model_id: str) -> str:
        if not model_id or model_id.startswith(("amazon.", "us.")):
            return model_id
        if any(m in model_id for m in ["anthropic", "cohere"]):
            return f"us.{model_id}"
        return model_id

