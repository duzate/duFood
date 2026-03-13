## Projeto: Assistente de Receitas Inteligente com RAG

### Tema

Construção de um **assistente culinário inteligente** que recomenda receitas e responde perguntas usando **RAG (Retrieval-Augmented Generation)**. O sistema utiliza um dataset público com receitas e imagens e realiza busca semântica para encontrar receitas relevantes a partir de ingredientes ou perguntas do usuário.

O sistema será implementado com arquitetura serverless na **Amazon Web Services**, usando embeddings vetoriais para recuperar receitas semanticamente similares.

---

# 1. Dataset Utilizado

Dataset público do **Kaggle**:

**Food Ingredients and Recipes Dataset with Images**

Origem: site Epicurious.

### Tamanho

* 13.582 receitas
* 13.582 imagens associadas
* ~26 MB CSV
* ~238 MB imagens

### Estrutura do dataset

O CSV possui as colunas:

```text
Title
Ingredients
Instructions
Image_Name
Cleaned_Ingredients
```

Descrição:

**Title**
Nome da receita.

**Ingredients**
Lista de ingredientes extraída do site.

**Instructions**
Modo de preparo da receita.

**Image_Name**
Nome do arquivo de imagem correspondente.

**Cleaned_Ingredients**
Versão pré-processada dos ingredientes.

Exemplo de registro:

```
Title: Crispy Salt and Pepper Potatoes
Ingredients: egg whites, potatoes, salt
Instructions: Preheat oven to 400°F...
Image_Name: crispy-salt-and-pepper-potatoes-dan-kluger
```

As imagens ficam em um diretório compactado e são associadas via `Image_Name`.

---

# 2. Objetivo do Sistema

Permitir que o usuário:

* procure receitas por ingredientes
* receba sugestões culinárias
* visualize imagens da receita
* faça perguntas sobre preparo

Exemplo de pergunta:

```
O que posso cozinhar com frango, arroz e cenoura?
```

O sistema encontrará a receita mais similar usando **busca vetorial**.

---

# 3. Arquitetura Geral

Arquitetura serverless:

```
Usuário
   ↓
Streamlit (Frontend)
   ↓
API Gateway
   ↓
Lambda
   ↓
FastAPI
   ↓
Pipeline RAG
   ↓
S3 Vector Store
   ↓
LLM
```

Componentes principais:

Frontend

* **Streamlit**

Backend

* **FastAPI**

Compute

* **AWS Lambda**

Storage

* **Amazon S3**

Embeddings

* **Cohere** embeddings v4

Orquestração RAG

* **LangChain**

---

# 4. Pipeline de Ingestão

## 1. Upload do dataset

O CSV é carregado e processado.

Passos:

1. carregar CSV
2. limpar ingredientes
3. combinar texto

Texto final usado para embedding:

```
Title + Ingredients + Instructions
```

Exemplo:

```
Crispy Salt and Pepper Potatoes
Ingredients: potatoes, egg whites, salt
Instructions: Preheat oven to 400°F...
```

---

## 2. Chunking

Cada receita vira um documento.

Configuração típica:

```
chunk_size = 800
overlap = 100
```

---

## 3. Geração de Embeddings

Embeddings gerados usando **Cohere Embeddings v4**.

Cada receita vira um vetor semântico.

---

## 4. Armazenamento Vetorial

Os vetores são armazenados no **Amazon S3** como vector store.

Estrutura:

```
s3://recipe-rag/

vectors/
metadata/
chunks/
images/
```

Metadados armazenados:

```
recipe_title
ingredients
image_path
instructions
```

---

# 5. Pipeline de Consulta

Quando o usuário faz uma pergunta:

1. pergunta → embedding
2. busca vetorial
3. recuperação das receitas mais próximas

Configuração:

```
top_k = 3
```

Retorna:

* receita mais similar
* ingredientes
* instruções
* imagem

---

# 6. Interface do Usuário

Interface construída com **Streamlit**.

A interface será visual e clara.

Layout:

```
---------------------------------
🍳 AI Recipe Assistant
---------------------------------

[ Campo de busca ]

Exemplo:
"Tenho frango e arroz"

[ botão buscar ]

---------------------------------

Resultado

Imagem da receita

Nome da receita

Ingredientes

Modo de preparo
```

---

# 7. Visualização da Receita

A interface mostra claramente:

* imagem da receita
* ingredientes
* instruções
* similaridade encontrada

Exemplo:

```
Recipe Found

Chicken and Rice With Leeks

Ingredients
- chicken thighs
- rice
- leek
- butter

Instructions
1. Season chicken
2. Cook rice
3. Combine ingredients
```

Imagem exibida usando o campo:

```
Image_Name
```

---

# 8. API Backend

Endpoints principais:

### Upload dataset

```
POST /ingest
```

Processa CSV e gera embeddings.

---

### Consulta

```
POST /search
```

Recebe:

```
{
  "query": "frango e batata"
}
```

Retorna:

```
recipe
ingredients
instructions
image
score
```

---

# 9. Infraestrutura Cloud

Infraestrutura criada com **Terraform**.

Recursos:

* S3 bucket
* Lambda
* API Gateway
* IAM roles

---

# 10. CI/CD

Pipeline de deploy:

* **GitHub Actions**
* **AWS CodePipeline**

Fluxo:

```
Push GitHub
↓
Testes automáticos
↓
Build Docker
↓
Deploy Lambda
```

---

# 11. Estrutura do Projeto

```
recipe-rag/

data/
recipes.csv
images/

api/
main.py
rag_pipeline.py

frontend/
streamlit_app.py

tests/

terraform/

Dockerfile
requirements.txt
```

---

# 12. Resultado Final

O sistema permitirá:

* busca semântica de receitas
* recomendação baseada em ingredientes
* visualização de imagens das receitas
* consulta rápida em milhares de receitas
* arquitetura escalável na AWS

---

Se quiser, posso também te mostrar **uma arquitetura ainda mais forte desse projeto (nível FAANG / big tech)** adicionando:

* **cache vetorial**
* **reranking semântico**
* **busca híbrida (BM25 + embeddings)**
* **ranking de receitas por ingredientes disponíveis**

que deixaria o projeto **muito mais forte para portfólio de AI Engineer**.
