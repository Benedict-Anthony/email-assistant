#!/bin/bash
# Helper script to prepare for Docker build
# Handles file structure and creates required placeholder files

set -e

SERVICE_ACCOUNT_FILE="${SERVICE_ACCOUNT_FILE:-helpy-proto-1-21070ce3141d.json}"

echo "Preparing Docker build..."

# Check if we're in backend-api directory
if [ ! -f "Dockerfile" ]; then
    echo "Error: Dockerfile not found. Please run this script from the backend-api directory."
    echo "Current directory: $(pwd)"
    exit 1
fi

# Check if JSON file exists in current directory
if [ ! -f "$SERVICE_ACCOUNT_FILE" ]; then
    # Check if it exists in parent directory
    if [ -f "../$SERVICE_ACCOUNT_FILE" ]; then
        echo "Found $SERVICE_ACCOUNT_FILE in parent directory. Copying to current directory..."
        cp "../$SERVICE_ACCOUNT_FILE" .
    else
        echo "Creating empty $SERVICE_ACCOUNT_FILE placeholder (Cloud Run uses Secret Manager)"
        echo '{}' > "$SERVICE_ACCOUNT_FILE"
    fi
else
    echo "$SERVICE_ACCOUNT_FILE already exists in current directory."
fi

# Create empty .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating empty .env placeholder (Cloud Run uses --set-env-vars)"
    touch .env
fi

# Create docker-entrypoint.sh if it doesn't exist
if [ ! -f docker-entrypoint.sh ]; then
    echo "Creating docker-entrypoint.sh"
    cat > docker-entrypoint.sh << 'EOF'
#!/bin/sh
set -e
if [ ! -f /app/.env ]; then
    echo "No .env file found, using environment variables from Cloud Run"
fi
SERVICE_ACCOUNT_FILE="${SERVICE_ACCOUNT_FILE:-helpy-proto-1-21070ce3141d.json}"
if [ ! -f "/app/$SERVICE_ACCOUNT_FILE" ] && [ -z "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
    echo "Warning: No service account file found and GOOGLE_APPLICATION_CREDENTIALS not set"
    echo "Make sure to set GOOGLE_APPLICATION_CREDENTIALS via Secret Manager in Cloud Run"
fi
exec "$@"
EOF
    chmod +x docker-entrypoint.sh
fi

echo ""
echo "Build preparation complete!"
echo ""
echo "Files ready for build:"
echo "  ✓ Dockerfile"
echo "  ✓ $SERVICE_ACCOUNT_FILE"
echo "  ✓ .env"
echo "  ✓ docker-entrypoint.sh (optional)"
echo ""
echo "You can now run:"
echo "  docker build -t us-west2-docker.pkg.dev/helpy-proto-1/proto-artifacts/proto-api:v1 ."






