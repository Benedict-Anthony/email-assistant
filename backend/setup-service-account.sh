#!/bin/bash
# Quick setup script for service account on Cloud Run

set -e

PROJECT_ID=$(gcloud config get-value project)
REGION="${REGION:-us-west2}"
SERVICE_NAME="${SERVICE_NAME:-email-assistant-api}"
SECRET_NAME="${SECRET_NAME:-google-application-credentials}"
SA_FILE="${SA_FILE:-helpy-proto-1-21070ce3141d.json}"

echo "=========================================="
echo "Service Account Setup for Cloud Run"
echo "=========================================="
echo "Project: $PROJECT_ID"
echo "Region: $REGION"
echo "Service: $SERVICE_NAME"
echo "Secret: $SECRET_NAME"
echo "=========================================="
echo ""

# Check if service account file exists
if [ ! -f "$SA_FILE" ]; then
    echo "❌ Error: Service account file not found: $SA_FILE"
    echo "Please provide the path to your service account JSON file:"
    echo "  export SA_FILE=/path/to/your-service-account.json"
    echo "  ./setup-service-account.sh"
    exit 1
fi

echo "Step 1: Creating/updating secret in Secret Manager..."
if gcloud secrets describe "$SECRET_NAME" --project="$PROJECT_ID" &>/dev/null; then
    echo "  ✓ Secret exists, adding new version..."
    gcloud secrets versions add "$SECRET_NAME" \
        --data-file="$SA_FILE" \
        --project="$PROJECT_ID"
    echo "  ✓ New version added"
else
    echo "  ✓ Creating new secret..."
    gcloud secrets create "$SECRET_NAME" \
        --data-file="$SA_FILE" \
        --replication-policy="automatic" \
        --project="$PROJECT_ID"
    echo "  ✓ Secret created"
fi

# Step 2: Get Cloud Run service account
echo ""
echo "Step 2: Getting Cloud Run service account..."
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format="value(projectNumber)")
RUN_SERVICE_ACCOUNT="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
echo "  ✓ Service account: $RUN_SERVICE_ACCOUNT"

# Step 3: Grant permissions
echo ""
echo "Step 3: Granting secret access permissions..."
if gcloud secrets get-iam-policy "$SECRET_NAME" --project="$PROJECT_ID" | grep -q "$RUN_SERVICE_ACCOUNT"; then
    echo "  ✓ Permissions already granted"
else
    gcloud secrets add-iam-policy-binding "$SECRET_NAME" \
        --member="serviceAccount:${RUN_SERVICE_ACCOUNT}" \
        --role="roles/secretmanager.secretAccessor" \
        --project="$PROJECT_ID" \
        --quiet
    echo "  ✓ Permissions granted"
fi

# Step 4: Update Cloud Run service
echo ""
echo "Step 4: Updating Cloud Run service to use secret..."
gcloud run services update "$SERVICE_NAME" \
    --region="$REGION" \
    --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=${SECRET_NAME}:latest" \
    --project="$PROJECT_ID" \
    --quiet

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Check logs: gcloud run services logs read $SERVICE_NAME --region $REGION --limit 50"
echo "  2. Look for: 'Service Account Configuration' messages"
echo "  3. Verify: '✓ GOOGLE_APPLICATION_CREDENTIALS is set'"
echo ""

