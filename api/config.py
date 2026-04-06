import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    # Marcadores vazios permitem avaliação em tempo de execução no __post_init__
    aws_region: str = ""
    s3_bucket: str = ""
    vector_bucket_name: str = ""
    vector_index_name: str = ""
    bedrock_model_id: str = ""
    llm_model_id: str = ""

    # Valores numéricos padrão como InitVar não funcionariam bem com dataclasses puras,
    # então usamos tipos compatíveis e tratamos no post_init.
    llm_max_tokens: int = 1024
    output_dimension: int = 1024
    top_k_default: int = 3
    max_rows: int = 1000

    def __post_init__(self):
        # Carrega do ambiente APENAS se o valor for o default (vazio ou padrão numérico)
        # permitindo que monkeypatch do pytest funcione ou que o construtor aceite overrides.
        self.aws_region = self.aws_region or os.getenv("AWS_REGION", "")
        self.s3_bucket = self.s3_bucket or os.getenv("S3_BUCKET", "")
        self.vector_bucket_name = self.vector_bucket_name or os.getenv("VECTOR_BUCKET_NAME", "")
        self.vector_index_name = self.vector_index_name or os.getenv("VECTOR_INDEX_NAME", "")
        self.bedrock_model_id = self.bedrock_model_id or os.getenv("BEDROCK_MODEL_ID", "")
        self.llm_model_id = self.llm_model_id or os.getenv("LLM_MODEL_ID", "")

        # Converte tipos se vierem como string (do os.getenv) ou mantém o default numérico
        self.llm_max_tokens = int(os.getenv("LLM_MAX_TOKENS", str(self.llm_max_tokens)))
        self.output_dimension = int(os.getenv("OUTPUT_DIMENSION", str(self.output_dimension)))
        self.top_k_default = int(os.getenv("TOP_K_DEFAULT", str(self.top_k_default)))
        self.max_rows = int(os.getenv("MAX_ROWS", str(self.max_rows)))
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

