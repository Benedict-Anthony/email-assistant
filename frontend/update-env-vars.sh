#!/bin/bash
# Script to update Cloud Run frontend environment variables

set -e

SERVICE_NAME="${1:-email-assistant-web}"
REGION="${2:-us-west2}"
BACKEND_URL="${3:-https://proto-api-47136482199.europe-west1.run.app}"

echo "Updating environment variables for Cloud Run service..."
echo "Service: ${SERVICE_NAME}"
echo "Region: ${REGION}"
echo "Backend URL: ${BACKEND_URL}"
echo ""

# First, let's check if the service exists and get its current region
echo "Checking service details..."
if gcloud run services describe "${SERVICE_NAME}" --region="${REGION}" &>/dev/null; then
    echo "✓ Service found in region: ${REGION}"
else
    echo "⚠ Service not found in ${REGION}, trying to find it..."
    # Try to find the service
    FOUND_REGION=$(gcloud run services list --filter="metadata.name:${SERVICE_NAME}" --format="value(metadata.labels.cloud.googleapis.com/location)" | head -1)
    if [ -n "$FOUND_REGION" ]; then
        echo "✓ Found service in region: ${FOUND_REGION}"
        REGION="${FOUND_REGION}"
    else
        echo "✗ Service '${SERVICE_NAME}' not found. Available services:"
        gcloud run services list --format="table(metadata.name,metadata.labels.cloud.googleapis.com/location)"
        exit 1
    fi
fi

echo ""
echo "Updating environment variables..."
gcloud run services update "${SERVICE_NAME}" \
    --region="${REGION}" \
    --update-env-vars "VITE_API_BASE_URL=${BACKEND_URL},VITE_APP_ENV=production"

echo ""
echo "✓ Environment variables updated successfully!"
echo ""
echo "Verifying update..."
gcloud run services describe "${SERVICE_NAME}" \
    --region="${REGION}" \
    --format="value(spec.template.spec.containers[0].env)" | grep VITE_API_BASE_URL || echo "Note: Check logs to verify env vars are set"

echo ""
echo "Service URL:"
gcloud run services describe "${SERVICE_NAME}" \
    --region="${REGION}" \
    --format="value(status.url)"

echo ""
echo "To check logs:"
echo "  gcloud run services logs read ${SERVICE_NAME} --region ${REGION} --limit 20"






