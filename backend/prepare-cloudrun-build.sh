#!/bin/bash
# Helper script to prepare for Cloud Run Docker build
# Creates empty placeholder files if they don't exist

set -e

SERVICE_ACCOUNT_FILE="${SERVICE_ACCOUNT_FILE:-helpy-proto-1-21070ce3141d.json}"

echo "Preparing Cloud Run build..."

# Create empty .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating empty .env placeholder (Cloud Run uses --set-env-vars)"
    touch .env
fi

# Create empty service account file if it doesn't exist
if [ ! -f "$SERVICE_ACCOUNT_FILE" ]; then
    echo "Creating empty $SERVICE_ACCOUNT_FILE placeholder (Cloud Run uses Secret Manager)"
    echo '{}' > "$SERVICE_ACCOUNT_FILE"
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

echo "Build preparation complete!"
echo "You can now run: docker build -t YOUR_IMAGE_TAG ."

