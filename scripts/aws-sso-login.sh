#!/bin/bash
# AWS SSO login — configura tudo do zero via SSO, e reaproveita sessão se ativa.

export PATH="/snap/bin:$HOME/.local/bin:$PATH"

PROFILE="duzate"
SSO_START_URL="https://d-90660714c0.awsapps.com/start"
SSO_REGION="us-east-1"
SSO_ACCOUNT_ID="710857569810"
SSO_ROLE_NAME="AdministratorAccess"
REGION="us-east-1"

# ── 1. Garante que o diretório ~/.aws existe ───────────────────────────────────
mkdir -p "$HOME/.aws"

# ── 2. Configura o ~/.aws/config adequadamente ────────────────────────────────
cat > "$HOME/.aws/config" << EOF
[default]
region = $REGION
output = json

[profile $PROFILE]
sso_start_url = $SSO_START_URL
sso_region = $SSO_REGION
sso_account_id = $SSO_ACCOUNT_ID
sso_role_name = $SSO_ROLE_NAME
region = $REGION
output = json
EOF

echo "✓ ~/.aws/config configurado (perfil: $PROFILE)"

# ── 3. Verifica se a sessão SSO já é válida ────────────────────────────────────
echo ""
echo "Verificando se a sessão SSO atual ainda é válida..."
if aws sts get-caller-identity --profile "$PROFILE" &>/dev/null; then
    echo "✓ Sessão SSO ativa! Reaproveitando credenciais existentes..."
else
    echo "Sessão SSO expirada ou não encontrada."
    echo "Abrindo login AWS SSO..."
    echo "Cole/abra a URL exibida abaixo no navegador para concluir."
    echo ""
    aws sso login --no-browser --profile "$PROFILE" || exit 1
fi

# ── 4. Exporta credenciais temporárias para o perfil default ──────────────────
echo ""
echo "Exportando credenciais SSO para o perfil [default]..."
eval "$(aws configure export-credentials --profile "$PROFILE" --format env 2>/dev/null)"

if [ -z "$AWS_ACCESS_KEY_ID" ]; then
    echo "Erro: falha ao extrair credenciais temporárias do SSO."
    exit 1
fi

aws configure set aws_access_key_id     "$AWS_ACCESS_KEY_ID"     --profile default
aws configure set aws_secret_access_key "$AWS_SECRET_ACCESS_KEY" --profile default
aws configure set aws_session_token     "$AWS_SESSION_TOKEN"     --profile default
aws configure set region                "$REGION"                --profile default

# ── 5. Verifica a identidade ──────────────────────────────────────────────────
echo ""
echo "Verificando identidade (profile: default):"
aws sts get-caller-identity --profile default

echo ""
echo "✓ AWS SSO configurado e conectado com sucesso!"