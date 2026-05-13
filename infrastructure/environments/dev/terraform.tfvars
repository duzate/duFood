# Configurações do Ambiente de Desenvolvimento (duFood)

aws_region   = "us-east-1"
environment  = "dev"
project_name = "dufood"

# Configurações Vetoriais (S3 Vectors)
vector_index_name      = "recipes-index"
vector_dimension       = 1024
vector_distance_metric = "cosine"

# Modelos Bedrock
bedrock_embedding_model_id = "cohere.embed-v4:0"
bedrock_llm_model_id       = "anthropic.claude-haiku-4-5-20251001-v1:0"

# Configurações da Lambda
package_type       = "Zip"
lambda_memory_size = 512
lambda_zip_path    = "../../../lambda.zip"
# image_uri        = "710857569810.dkr.ecr.us-east-1.amazonaws.com/dufood-api:latest" # Use se package_type for 'Image'

# LLM & RAG
llm_max_tokens = 400
top_k_default  = 3

# CORS
cors_allowed_origins = ["*"]
