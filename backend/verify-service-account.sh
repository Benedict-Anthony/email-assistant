#!/bin/bash
# Verification script to check service account JSON loading

set -e

echo "=========================================="
echo "Service Account Configuration Verification"
echo "=========================================="
echo ""

# Check if service account file exists in expected location
SERVICE_ACCOUNT_FILE="${SERVICE_ACCOUNT_FILE:-helpy-proto-1-21070ce3141d.json}"
SA_FILE_PATH="/app/$SERVICE_ACCOUNT_FILE"

echo "1. Checking service account file location:"
echo "   Expected file: $SA_FILE_PATH"

if [ -f "$SA_FILE_PATH" ]; then
    echo "   ✅ Service account file found: $SA_FILE_PATH"
    echo "   File size: $(stat -c%s "$SA_FILE_PATH" 2>/dev/null || stat -f%z "$SA_FILE_PATH" 2>/dev/null) bytes"
    
    # Check if it's valid JSON
    if command -v python3 &> /dev/null; then
        if python3 -m json.tool "$SA_FILE_PATH" > /dev/null 2>&1; then
            echo "   ✅ File is valid JSON"
            
            # Extract service account email
            SA_EMAIL=$(python3 -c "import json; print(json.load(open('$SA_FILE_PATH')).get('client_email', 'Not found'))" 2>/dev/null || echo "Could not extract")
            if [ "$SA_EMAIL" != "Not found" ] && [ -n "$SA_EMAIL" ]; then
                echo "   ✅ Service account email: $SA_EMAIL"
            fi
        else
            echo "   ⚠️  File exists but is not valid JSON (might be placeholder)"
        fi
    fi
else
    echo "   ⚠️  Service account file not found at: $SA_FILE_PATH"
    echo "      (This is OK if using Cloud Run Secret Manager)"
fi

echo ""
echo "2. Checking GOOGLE_APPLICATION_CREDENTIALS environment variable:"

if [ -n "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
    echo "   ✅ GOOGLE_APPLICATION_CREDENTIALS is set"
    echo "   Path: $GOOGLE_APPLICATION_CREDENTIALS"
    
    if [ -f "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
        echo "   ✅ File exists at specified path"
        
        # Check if it's valid JSON
        if command -v python3 &> /dev/null; then
            if python3 -m json.tool "$GOOGLE_APPLICATION_CREDENTIALS" > /dev/null 2>&1; then
                echo "   ✅ File is valid JSON"
                
                # Extract service account email
                SA_EMAIL=$(python3 -c "import json; print(json.load(open('$GOOGLE_APPLICATION_CREDENTIALS')).get('client_email', 'Not found'))" 2>/dev/null || echo "Could not extract")
                if [ "$SA_EMAIL" != "Not found" ] && [ -n "$SA_EMAIL" ]; then
                    echo "   ✅ Service account email: $SA_EMAIL"
                fi
            else
                echo "   ❌ File exists but is not valid JSON"
            fi
        fi
    else
        echo "   ❌ File does not exist at specified path"
        echo "      This might indicate a Secret Manager mounting issue"
    fi
else
    echo "   ⚠️  GOOGLE_APPLICATION_CREDENTIALS is not set"
    echo "      (Will try to use file in /app/ if it exists)"
fi

echo ""
echo "3. Checking Secret Manager mount (Cloud Run):"

# Check common Secret Manager mount locations
SECRET_MOUNT_PATHS=(
    "/etc/secrets/google-application-credentials"
    "/secrets/google-application-credentials"
    "/run/secrets/google-application-credentials"
)

FOUND_SECRET=0
for path in "${SECRET_MOUNT_PATHS[@]}"; do
    if [ -f "$path" ]; then
        echo "   ✅ Found secret at: $path"
        FOUND_SECRET=1
        break
    fi
done

if [ $FOUND_SECRET -eq 0 ]; then
    echo "   ⚠️  No Secret Manager mount found at common locations"
    echo "      (This is OK if using file-based approach)"
fi

echo ""
echo "4. Final Status:"

if [ -n "$GOOGLE_APPLICATION_CREDENTIALS" ] && [ -f "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
    echo "   ✅ Service account credentials are properly configured"
    echo "   ✅ Using: $GOOGLE_APPLICATION_CREDENTIALS"
    exit 0
elif [ -f "$SA_FILE_PATH" ]; then
    echo "   ✅ Service account file found (will be set by entrypoint)"
    exit 0
else
    echo "   ❌ No service account credentials found"
    echo "   Please ensure either:"
    echo "   1. Secret Manager is configured in Cloud Run, OR"
    echo "   2. Service account file exists at: $SA_FILE_PATH"
    exit 1
fi

