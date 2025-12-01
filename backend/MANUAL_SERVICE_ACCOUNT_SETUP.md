# Manual Service Account Setup on Cloud Run

This guide shows you how to manually set up service account credentials on Cloud Run using Secret Manager.

## Option 1: Using Secret Manager (Recommended)

### Step 1: Create Secret in Secret Manager

```bash
# 1. Upload your service account JSON file to Secret Manager
gcloud secrets create google-application-credentials \
    --data-file=helpy-proto-1-21070ce3141d.json \
    --replication-policy="automatic"

# Or if secret already exists, add a new version
gcloud secrets versions add google-application-credentials \
    --data-file=helpy-proto-1-21070ce3141d.json
```

### Step 2: Grant Cloud Run Service Account Access

```bash
# Get your Cloud Run service account email
PROJECT_NUMBER=$(gcloud projects describe $(gcloud config get-value project) --format="value(projectNumber)")
SERVICE_ACCOUNT="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

# Grant secret accessor role
gcloud secrets add-iam-policy-binding google-application-credentials \
    --member="serviceAccount:${SERVICE_ACCOUNT}" \
    --role="roles/secretmanager.secretAccessor"
```

### Step 3: Update Cloud Run Service to Use Secret

```bash
gcloud run services update email-assistant-api \
    --region us-west2 \
    --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=google-application-credentials:latest"
```

## Option 2: Direct Environment Variable (Not Recommended - Secrets Visible)

⚠️ **Warning**: This exposes your service account JSON in environment variables, which is less secure.

```bash
# Read your service account file content
SA_CONTENT=$(cat helpy-proto-1-21070ce3141d.json)

# Set as environment variable (not secure for production)
gcloud run services update email-assistant-api \
    --region us-west2 \
    --set-env-vars "GOOGLE_APPLICATION_CREDENTIALS_CONTENT=${SA_CONTENT}"

# Then modify your entrypoint script to write this to a file
```

## Option 3: Using Cloud Build Substitutions

If you're deploying via Cloud Build, you can set the secret name in your build:

```bash
# Deploy with custom secret name
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_GOOGLE_APPLICATION_CREDENTIALS_SECRET="google-application-credentials"
```

## Option 4: Manual File Upload (For Testing)

If you want to test with the file directly in the image:

### Step 1: Ensure file exists in backend directory

```bash
cd backend
# Make sure your service account file is here
ls -la helpy-proto-1-21070ce3141d.json
```

### Step 2: Build and deploy

The Dockerfile will automatically copy it:

```bash
docker build -t your-image-name .
# Or use Cloud Build
gcloud builds submit --config=cloudbuild.yaml
```

### Step 3: Verify in logs

```bash
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 50 | grep "Service Account Configuration"
```

## Quick Setup Script

Here's a complete script to set everything up:

```bash
#!/bin/bash
# Quick setup script for service account on Cloud Run

PROJECT_ID=$(gcloud config get-value project)
REGION="us-west2"
SERVICE_NAME="email-assistant-api"
SECRET_NAME="google-application-credentials"
SA_FILE="helpy-proto-1-21070ce3141d.json"

echo "Setting up service account for Cloud Run..."

# Check if service account file exists
if [ ! -f "$SA_FILE" ]; then
    echo "❌ Error: Service account file not found: $SA_FILE"
    exit 1
fi

# Step 1: Create or update secret
echo "Step 1: Creating/updating secret in Secret Manager..."
if gcloud secrets describe "$SECRET_NAME" &>/dev/null; then
    echo "  Secret exists, adding new version..."
    gcloud secrets versions add "$SECRET_NAME" --data-file="$SA_FILE"
else
    echo "  Creating new secret..."
    gcloud secrets create "$SECRET_NAME" \
        --data-file="$SA_FILE" \
        --replication-policy="automatic"
fi

# Step 2: Get Cloud Run service account
echo "Step 2: Getting Cloud Run service account..."
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format="value(projectNumber)")
RUN_SERVICE_ACCOUNT="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
echo "  Service account: $RUN_SERVICE_ACCOUNT"

# Step 3: Grant permissions
echo "Step 3: Granting secret access permissions..."
gcloud secrets add-iam-policy-binding "$SECRET_NAME" \
    --member="serviceAccount:${RUN_SERVICE_ACCOUNT}" \
    --role="roles/secretmanager.secretAccessor" \
    --quiet

# Step 4: Update Cloud Run service
echo "Step 4: Updating Cloud Run service to use secret..."
gcloud run services update "$SERVICE_NAME" \
    --region="$REGION" \
    --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=${SECRET_NAME}:latest"

echo ""
echo "✅ Setup complete!"
echo ""
echo "Verify with:"
echo "  gcloud run services logs read $SERVICE_NAME --region $REGION --limit 50 | grep 'Service Account Configuration'"
```

## Manual Verification Steps

After setting up, verify it's working:

### 1. Check Secret Exists

```bash
gcloud secrets list | grep google-application-credentials
```

### 2. Check Cloud Run Configuration

```bash
# Check environment variables
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format="yaml(spec.template.spec.containers[0].env)"

# Check secret mounts
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format="yaml(spec.template.spec.containers[0].volumeMounts)"
```

### 3. Check Container Logs

```bash
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 100 | grep -A 10 "Service Account Configuration"
```

Expected output:

```
Service Account Configuration:
  ✓ GOOGLE_APPLICATION_CREDENTIALS is already set (Cloud Run Secret Manager)
  Path: /etc/secrets/google-application-credentials
  ✓ Service account file exists at specified path
```

### 4. Verify Environment Check

```bash
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 50 | grep "GOOGLE_APPLICATION_CREDENTIALS"
```

Should show:

```
  ✓ GOOGLE_APPLICATION_CREDENTIALS is set
```

## Troubleshooting

### Problem: "Permission denied" when accessing secret

```bash
# Re-grant permissions
PROJECT_NUMBER=$(gcloud projects describe $(gcloud config get-value project) --format="value(projectNumber)")
gcloud secrets add-iam-policy-binding google-application-credentials \
    --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"
```

### Problem: Secret not found

```bash
# Check if secret exists
gcloud secrets list

# Create it if missing
gcloud secrets create google-application-credentials \
    --data-file=helpy-proto-1-21070ce3141d.json \
    --replication-policy="automatic"
```

### Problem: Cloud Run service not using secret

```bash
# Force update with secret
gcloud run services update email-assistant-api \
    --region us-west2 \
    --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=google-application-credentials:latest" \
    --update-env-vars "GOOGLE_APPLICATION_CREDENTIALS="  # Clear any direct env var
```

## Summary

**Recommended Approach**: Use Secret Manager (Option 1)

- ✅ Secure (credentials stored in Secret Manager)
- ✅ Managed by Google Cloud
- ✅ Easy to rotate/update
- ✅ Works with your current cloudbuild.yaml

**Quick Setup**:

1. Create secret: `gcloud secrets create google-application-credentials --data-file=helpy-proto-1-21070ce3141d.json`
2. Grant access: Use the script above or manual commands
3. Update service: `gcloud run services update email-assistant-api --region us-west2 --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=google-application-credentials:latest"`
4. Verify: Check logs for "Service Account Configuration" messages
