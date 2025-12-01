#!/bin/sh
# Script to inject runtime environment variables into config.js
# This runs at container startup for Cloud Run deployments
# Also loads from .env file if it exists (for local Docker runs)

set -e

CONFIG_FILE="/usr/share/nginx/html/config.js"
ENV_FILE="/app/.env"

# Load .env file if it exists (for local Docker runs)
# Environment variables from Cloud Run or command line take precedence
if [ -f "$ENV_FILE" ]; then
    echo "Loading environment variables from $ENV_FILE..."
    # Export variables from .env file, but don't override existing ones
    while IFS= read -r line || [ -n "$line" ]; do
        # Skip empty lines and comments
        case "$line" in
            ''|\#*)
                continue
                ;;
        esac
        
        # Extract key and value
        key=$(echo "$line" | cut -d '=' -f1 | xargs | tr -d '[:space:]')
        [ -z "$key" ] && continue
        
        # Only set if not already defined (Cloud Run env vars take precedence)
        eval "current_value=\$$key"
        if [ -z "$current_value" ]; then
            value=$(echo "$line" | cut -d '=' -f2- | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
            # Remove surrounding quotes if present
            case "$value" in
                '"'*'"')
                    value=$(echo "$value" | sed 's/^"//;s/"$//')
                    ;;
                "'"*"'")
                    value=$(echo "$value" | sed "s/^'//;s/'$//")
                    ;;
            esac
            export "$key=$value"
            echo "  ✓ Loaded from .env: $key"
        else
            echo "  ⊙ Skipped from .env: $key (already set)"
        fi
    done < "$ENV_FILE"
    echo "Finished loading .env file"
else
    echo "No .env file found, using environment variables from Cloud Run or defaults"
fi

# Get environment variables (with defaults)
# Cloud Run environment variables take precedence over .env file values
API_BASE_URL="${VITE_API_BASE_URL:-http://localhost:8000}"
APP_ENV="${VITE_APP_ENV:-production}"

# Remove trailing slashes
API_BASE_URL=$(echo "$API_BASE_URL" | sed 's:/*$::')

# Escape special characters for JavaScript string (handle quotes, backslashes, newlines)
escape_js() {
    echo "$1" | sed "s/\\\\/\\\\\\\\/g" | sed "s/'/\\\\'/g" | sed "s/\"/\\\\\"/g" | sed ':a;N;$!ba;s/\n/\\n/g'
}

ESCAPED_API_BASE_URL=$(escape_js "$API_BASE_URL")
ESCAPED_APP_ENV=$(escape_js "$APP_ENV")

# Generate config.js with proper escaping
cat > "$CONFIG_FILE" << EOF
// Runtime configuration injected at container startup
// Generated from environment variables
window.__APP_CONFIG__ = {
  VITE_API_BASE_URL: "${ESCAPED_API_BASE_URL}",
  VITE_APP_ENV: "${ESCAPED_APP_ENV}",
};
EOF

echo "=========================================="
echo "Runtime config injected successfully:"
echo "  VITE_API_BASE_URL: ${API_BASE_URL}"
echo "  VITE_APP_ENV: ${APP_ENV}"
echo "  Config file: ${CONFIG_FILE}"
echo "=========================================="

# Verify the file was created
if [ ! -f "$CONFIG_FILE" ]; then
    echo "ERROR: Failed to create config.js file!"
    exit 1
fi

# Show first few lines of config for verification
echo "Config.js contents:"
head -5 "$CONFIG_FILE"
echo ""

# Start nginx
exec nginx -g "daemon off;"

