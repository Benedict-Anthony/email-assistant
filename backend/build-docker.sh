#!/bin/bash
# Build script for Docker that handles optional files

set -e

SERVICE_ACCOUNT_FILE="${SERVICE_ACCOUNT_FILE:-service-account.json}"
BUILD_ENV="${BUILD_ENV:-production}"

# Create temporary directory for build context
TEMP_DIR=$(mktemp -d)
trap "rm -rf $TEMP_DIR" EXIT

# Copy all files except those in .dockerignore
rsync -av --exclude-from=.dockerignore \
    --exclude='.git' \
    --exclude='venv' \
    --exclude='env' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.pyo' \
    --exclude='*.log' \
    . "$TEMP_DIR/"

# For Cloud Run builds, create placeholder files if they don't exist
if [ "$BUILD_ENV" = "production" ]; then
    # Create empty .env if it doesn't exist (Cloud Run uses env vars)
    if [ ! -f "$TEMP_DIR/.env" ]; then
        touch "$TEMP_DIR/.env"
    fi
    
    # Create empty service account file if it doesn't exist (Cloud Run uses Secret Manager)
    if [ ! -f "$TEMP_DIR/$SERVICE_ACCOUNT_FILE" ]; then
        echo '{}' > "$TEMP_DIR/$SERVICE_ACCOUNT_FILE"
    fi
fi

# Build the Docker image
docker build \
    -t "${IMAGE_TAG:-us-west2-docker.pkg.dev/helpy-proto-1/proto-artifacts/proto-api:v1}" \
    --build-arg SERVICE_ACCOUNT_FILE="$SERVICE_ACCOUNT_FILE" \
    --build-arg BUILD_ENV="$BUILD_ENV" \
    -f Dockerfile \
    "$TEMP_DIR"

echo "Build complete!"






