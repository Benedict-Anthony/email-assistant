#!/bin/bash
# Helper script to prepare and deploy frontend to Cloud Run

set -e

PROJECT_ID="${PROJECT_ID:-helpy-proto-1}"
REGION="${REGION:-us-west2}"
BACKEND_SERVICE="${BACKEND_SERVICE:-email-assistant-api}"
FRONTEND_SERVICE="${FRONTEND_SERVICE:-email-assistant-web}"

echo "Preparing frontend deployment..."

# Get backend URL
echo "Fetching backend API URL..."
BACKEND_URL=$(gcloud run services describe "${BACKEND_SERVICE}" \
    --region "${REGION}" \
    --project "${PROJECT_ID}" \
    --format 'value(status.url)' 2>/dev/null || echo "")

if [ -z "$BACKEND_URL" ]; then
    echo "Error: Could not find backend service '${BACKEND_SERVICE}' in region '${REGION}'"
    echo "Please provide the backend URL manually:"
    read -p "Backend API URL (without /api/v1): " BACKEND_URL
fi

echo "Backend URL: ${BACKEND_URL}"
echo ""

# Confirm deployment
read -p "Deploy frontend to Cloud Run? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Deployment cancelled."
    exit 0
fi

# Deploy using Cloud Build
echo "Building and deploying..."
echo "Note: Environment variables will be set at runtime via Cloud Run"
gcloud builds submit \
    --config=cloudbuild.yaml \
    --project="${PROJECT_ID}" \
    --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}",_REGION="${REGION}"

echo ""
echo "Deployment complete!"
echo ""
echo "Get your frontend URL:"
echo "  gcloud run services describe ${FRONTEND_SERVICE} --region ${REGION} --format 'value(status.url)'"

