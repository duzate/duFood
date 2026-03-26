#!/usr/bin/env bash
set -euo pipefail

# Scripts to package Lambda function
PROJECT_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || echo "..")
cd "$PROJECT_ROOT"

echo "Cleanup old artifacts..."
rm -rf .package_tmp lambda.zip archive.zip

echo "Building lambda package..."
mkdir .package_tmp

# Install dependencies into temporary folder
pip install -r api/requirements-lambda.txt -t .package_tmp/ --upgrade

# Copy application code and entrypoint
cp -r api .package_tmp/
cp run.sh .package_tmp/

# Create the zip archive
python3 -c "import shutil; shutil.make_archive('lambda', 'zip', '.package_tmp')"

# Cleanup temporary folder
rm -rf .package_tmp
echo "Build complete: lambda.zip"
