#!/bin/bash
# Build script for Cloud Run deployment
# Handles file structure where service account JSON is in parent directory

set -e

# Configuration
SERVICE_ACCOUNT_FILE="${SERVICE_ACCOUNT_FILE:-helpy-proto-1-21070ce3141d.json}"
IMAGE_TAG="${IMAGE_TAG:-us-west2-docker.pkg.dev/helpy-proto-1/proto-artifacts/proto-api:v1}"
BUILD_DIR="${BUILD_DIR:-backend-api}"

echo "🔨 Preparing build for Cloud Run..."

# Check if we're in the right directory
if [ ! -d "$BUILD_DIR" ]; then
    echo "❌ Error: $BUILD_DIR directory not found"
    echo "   Please run this script from the helpy-assistant directory"
    exit 1
fi

# Copy service account file to build directory if it exists in parent
if [ -f "$SERVICE_ACCOUNT_FILE" ] && [ ! -f "$BUILD_DIR/$SERVICE_ACCOUNT_FILE" ]; then
    echo "📋 Copying $SERVICE_ACCOUNT_FILE to $BUILD_DIR/"
    cp "$SERVICE_ACCOUNT_FILE" "$BUILD_DIR/"
elif [ ! -f "$BUILD_DIR/$SERVICE_ACCOUNT_FILE" ]; then
    echo "⚠️  Creating empty placeholder $SERVICE_ACCOUNT_FILE (Cloud Run uses Secret Manager)"
    echo '{}' > "$BUILD_DIR/$SERVICE_ACCOUNT_FILE"
fi

# Create empty .env if needed
if [ ! -f "$BUILD_DIR/.env" ]; then
    echo "📝 Creating empty .env placeholder (Cloud Run uses --set-env-vars)"
    touch "$BUILD_DIR/.env"
fi

# Build the Docker image
echo "🐳 Building Docker image..."
cd "$BUILD_DIR"
docker build \
    --build-arg SERVICE_ACCOUNT_FILE="$SERVICE_ACCOUNT_FILE" \
    --build-arg BUILD_ENV=production \
    -t "$IMAGE_TAG" \
    .

echo ""
echo "✅ Build complete!"
echo "   Image: $IMAGE_TAG"
echo ""
echo "📤 To push to registry:"
echo "   docker push $IMAGE_TAG"

