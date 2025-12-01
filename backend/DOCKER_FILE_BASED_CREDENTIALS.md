# Docker File-Based Service Account Credentials

This setup allows your Docker container to automatically load the service account JSON file and set `GOOGLE_APPLICATION_CREDENTIALS` environment variable.

## How It Works

1. **Dockerfile** copies the service account JSON file into the image at `/app/helpy-proto-1-21070ce3141d.json`
2. **docker-entrypoint.sh** runs at container startup and:
   - Checks if `GOOGLE_APPLICATION_CREDENTIALS` is already set (e.g., from Secret Manager)
   - If not set, looks for the service account file at `/app/helpy-proto-1-21070ce3141d.json`
   - If found, sets `GOOGLE_APPLICATION_CREDENTIALS=/app/helpy-proto-1-21070ce3141d.json`
   - The environment variable is then available to your Python application

## Setup Instructions

### Step 1: Ensure Service Account File Exists

Make sure your service account JSON file is in the `backend/` directory:

```bash
cd backend
ls -la helpy-proto-1-21070ce3141d.json
```

If the file has a different name, update the Dockerfile:

```dockerfile
ARG SERVICE_ACCOUNT_FILE=your-service-account-file.json
```

### Step 2: Build Docker Image

The Dockerfile will automatically copy the service account file:

```bash
cd backend
docker build -t your-image-name .
```

Or using Cloud Build:

```bash
gcloud builds submit --config=cloudbuild.yaml
```

### Step 3: Deploy to Cloud Run

The `cloudbuild.yaml` is now configured to NOT use Secret Manager. The service account file is loaded from the Docker image automatically.

```bash
# Deploy via Cloud Build (automatic)
gcloud builds submit --config=cloudbuild.yaml

# OR deploy manually
gcloud run deploy email-assistant-api \
    --image gcr.io/YOUR_PROJECT/email-assistant-api \
    --region us-west2 \
    --allow-unauthenticated
```

**Note**: The environment variable `GOOGLE_APPLICATION_CREDENTIALS` will be set automatically by the entrypoint script - you don't need to set it manually in Cloud Run!

## Verification

After deployment, check the logs:

```bash
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 50 | grep -A 5 "Service Account Configuration"
```

You should see:

```
Service Account Configuration:
  ✓ Service account file found at: /app/helpy-proto-1-21070ce3141d.json
  ✓ Set GOOGLE_APPLICATION_CREDENTIALS=/app/helpy-proto-1-21070ce3141d.json
```

And in the environment check:

```
Environment check:
  ✓ GOOGLE_APPLICATION_CREDENTIALS is set
```

## Manual Override (Optional)

If you want to set `GOOGLE_APPLICATION_CREDENTIALS` manually via Cloud Run environment variables (e.g., to point to a different file or use Secret Manager):

```bash
gcloud run services update email-assistant-api \
    --region us-west2 \
    --set-env-vars "GOOGLE_APPLICATION_CREDENTIALS=/path/to/file.json"
```

**Note**: If you set it manually, the entrypoint script will detect it and won't override it.

## Security Considerations

⚠️ **Important**: This approach embeds the service account JSON file in your Docker image. Consider:

1. **File-based approach** (current setup):
   - ✅ Simple and straightforward
   - ✅ No Secret Manager setup needed
   - ⚠️ Service account file is in the Docker image (visible to anyone with image access)
   - ⚠️ Must rebuild image to update credentials

2. **Secret Manager approach** (alternative):
   - ✅ More secure (credentials stored separately)
   - ✅ Can update credentials without rebuilding image
   - ⚠️ Requires Secret Manager setup
   - ⚠️ Requires IAM permissions configuration

## Current Configuration

### Dockerfile
```dockerfile
# Copies service account file into image
COPY ${SERVICE_ACCOUNT_FILE} /app/${SERVICE_ACCOUNT_FILE}
```

### docker-entrypoint.sh
```bash
# Sets GOOGLE_APPLICATION_CREDENTIALS if file exists
if [ -f "/app/$SERVICE_ACCOUNT_FILE" ]; then
    export GOOGLE_APPLICATION_CREDENTIALS="/app/$SERVICE_ACCOUNT_FILE"
fi
```

### cloudbuild.yaml
```yaml
# No --set-secrets needed - file is in Docker image
# Entrypoint script sets GOOGLE_APPLICATION_CREDENTIALS automatically
```

## Troubleshooting

### Problem: Service account file not found

**Check if file exists in backend directory:**
```bash
cd backend
ls -la helpy-proto-1-21070ce3141d.json
```

**Verify file is copied in Docker:**
```bash
docker build -t test-image .
docker run --rm test-image ls -la /app/helpy-proto-1-21070ce3141d.json
```

### Problem: GOOGLE_APPLICATION_CREDENTIALS not set

**Check entrypoint logs:**
```bash
gcloud run services logs read email-assistant-api \
    --region us-west2 | grep "Service Account Configuration"
```

**Manually set it in Cloud Run:**
```bash
gcloud run services update email-assistant-api \
    --region us-west2 \
    --set-env-vars "GOOGLE_APPLICATION_CREDENTIALS=/app/helpy-proto-1-21070ce3141d.json"
```

## Summary

✅ **Automatic Setup**: Service account file is loaded from Docker image  
✅ **No Manual Configuration**: Entrypoint script sets environment variable automatically  
✅ **Works on Cloud Run**: No Secret Manager needed  
✅ **Override Capable**: Can still use Secret Manager or manual env vars if needed

Your Docker container will automatically load the service account JSON and set `GOOGLE_APPLICATION_CREDENTIALS` - no manual configuration needed!

