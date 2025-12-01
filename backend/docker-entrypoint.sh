#!/bin/sh
# Docker entrypoint script for Cloud Run
# Handles optional .env and service account files

set -e

# Load .env file if it exists
# .env file is the primary source, but Cloud Run env vars can override if set
if [ -f /app/.env ]; then
    echo "Loading environment variables from /app/.env..."
    # Use a safe method to load .env file
    # This handles basic KEY=VALUE format
    while IFS= read -r line || [ -n "$line" ]; do
        # Skip empty lines and comments
        case "$line" in
            ''|\#*)
                continue
                ;;
        esac
        
        # Extract key (everything before first =)
        key=$(echo "$line" | cut -d '=' -f1 | xargs | tr -d '[:space:]')
        
        # Skip if key is empty
        [ -z "$key" ] && continue
        
        # Extract value (everything after first =)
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
        
        # Check if variable is already set (Cloud Run env vars take precedence)
        eval "current_value=\$$key"
        if [ -z "$current_value" ]; then
            # Not set, load from .env file
            export "$key=$value"
            echo "  ✓ Loaded from .env: $key"
        else
            # Already set (from Cloud Run), skip .env value
            echo "  ⊙ Skipped .env: $key (overridden by Cloud Run env var)"
        fi
    done < /app/.env
    echo "Finished loading .env file"
else
    echo "⚠️  No .env file found at /app/.env"
    echo "   Using environment variables from Cloud Run or defaults only"
fi

# Handle service account credentials
SERVICE_ACCOUNT_FILE="${SERVICE_ACCOUNT_FILE:-helpy-proto-1-21070ce3141d.json}"

echo ""
echo "Service Account Configuration:"

# Priority 1: Check if GOOGLE_APPLICATION_CREDENTIALS is already set (Cloud Run Secret Manager)
if [ -n "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
    echo "  ✓ GOOGLE_APPLICATION_CREDENTIALS is already set (Cloud Run Secret Manager)"
    echo "  Path: $GOOGLE_APPLICATION_CREDENTIALS"
    
    # Verify the file exists
    if [ -f "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
        echo "  ✓ Service account file exists at specified path"
    else
        echo "  ⚠️  Warning: GOOGLE_APPLICATION_CREDENTIALS points to non-existent file: $GOOGLE_APPLICATION_CREDENTIALS"
        echo "  This might indicate a Secret Manager mounting issue"
    fi
# Priority 2: Check if service account file exists in /app/ (file-based approach)
elif [ -f "/app/$SERVICE_ACCOUNT_FILE" ]; then
    export GOOGLE_APPLICATION_CREDENTIALS="/app/$SERVICE_ACCOUNT_FILE"
    echo "  ✓ Service account file found at: /app/$SERVICE_ACCOUNT_FILE"
    echo "  ✓ Set GOOGLE_APPLICATION_CREDENTIALS=/app/$SERVICE_ACCOUNT_FILE"
# Priority 3: No service account found
else
    echo "  ⚠️  Warning: No service account credentials found"
    echo "  - GOOGLE_APPLICATION_CREDENTIALS is not set"
    echo "  - Service account file not found at: /app/$SERVICE_ACCOUNT_FILE"
    echo "  For Cloud Run: Make sure Secret Manager is configured with --set-secrets"
    echo "  For local dev: Make sure service account JSON file exists in backend/ directory"
fi

# Display loaded environment variables (without values for security)
echo ""
echo "Environment check:"
[ -n "$MONGODB_URL" ] && echo "  ✓ MONGODB_URL is set" || echo "  ✗ MONGODB_URL is not set"
[ -n "$MONGODB_DB" ] && echo "  ✓ MONGODB_DB is set (${MONGODB_DB})" || echo "  ✗ MONGODB_DB is not set"
[ -n "$GOOGLE_CLOUD_PROJECT" ] && echo "  ✓ GOOGLE_CLOUD_PROJECT is set (${GOOGLE_CLOUD_PROJECT})" || echo "  ✗ GOOGLE_CLOUD_PROJECT is not set"
[ -n "$VERTEX_AI_LOCATION" ] && echo "  ✓ VERTEX_AI_LOCATION is set (${VERTEX_AI_LOCATION})" || echo "  ✗ VERTEX_AI_LOCATION is not set"
[ -n "$GOOGLE_OAUTH2_CLIENT_ID" ] && echo "  ✓ GOOGLE_OAUTH2_CLIENT_ID is set" || echo "  ✗ GOOGLE_OAUTH2_CLIENT_ID is not set"
[ -n "$GOOGLE_OAUTH2_CLIENT_SECRET" ] && echo "  ✓ GOOGLE_OAUTH2_CLIENT_SECRET is set" || echo "  ✗ GOOGLE_OAUTH2_CLIENT_SECRET is not set"
[ -n "$GOOGLE_OAUTH2_REDIRECT_URI" ] && echo "  ✓ GOOGLE_OAUTH2_REDIRECT_URI is set" || echo "  ✗ GOOGLE_OAUTH2_REDIRECT_URI is not set"
[ -n "$FRONTEND_URL" ] && echo "  ✓ FRONTEND_URL is set" || echo "  ✗ FRONTEND_URL is not set"
[ -n "$GOOGLE_APPLICATION_CREDENTIALS" ] && echo "  ✓ GOOGLE_APPLICATION_CREDENTIALS is set" || echo "  ✗ GOOGLE_APPLICATION_CREDENTIALS is not set"
echo ""

# Execute the main command
exec "$@"






