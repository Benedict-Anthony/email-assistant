# Service Account JSON Verification Guide

## Current Setup

Your backend is configured to handle service account credentials in two ways:

### Option 1: Cloud Run Secret Manager (Recommended for Production)

The `cloudbuild.yaml` uses Secret Manager:

```yaml
--set-secrets
- "GOOGLE_APPLICATION_CREDENTIALS=${_GOOGLE_APPLICATION_CREDENTIALS_SECRET}:latest"
```

**How it works:**

1. Cloud Run mounts the secret as a file at a path like `/etc/secrets/google-application-credentials`
2. Cloud Run sets `GOOGLE_APPLICATION_CREDENTIALS` environment variable to point to that file
3. Your entrypoint script sees `GOOGLE_APPLICATION_CREDENTIALS` is already set and uses it

### Option 2: Service Account File in Docker Image (For Local Dev)

The Dockerfile copies a service account file:

```dockerfile
COPY ${SERVICE_ACCOUNT_FILE} /app/${SERVICE_ACCOUNT_FILE}
```

**How it works:**

1. Service account JSON file is copied into the image at `/app/helpy-proto-1-21070ce3141d.json`
2. Entrypoint script checks if `GOOGLE_APPLICATION_CREDENTIALS` is set
3. If not set, it sets it to `/app/helpy-proto-1-21070ce3141d.json`

## Verification Steps

### 1. Check Cloud Run Secret Manager Configuration

```bash
# List secrets
gcloud secrets list

# Check if google-application-credentials secret exists
gcloud secrets describe google-application-credentials

# Check secret permissions
gcloud secrets get-iam-policy google-application-credentials
```

### 2. Check Cloud Run Service Configuration

```bash
# Check if secret is mounted
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format="json(spec.template.spec.containers[0].env)"

# Check service account used by Cloud Run
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format="json(spec.template.spec.serviceAccountName)"
```

### 3. Check Container Logs

After deployment, check the logs:

```bash
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 100
```

**Look for:**

- `"✓ GOOGLE_APPLICATION_CREDENTIALS is set"` - Should be set
- `"GOOGLE_APPLICATION_CREDENTIALS already set to: ..."` - Secret Manager path
- `"Service account file found: /app/..."` - File-based path (if not using Secret Manager)

### 4. Test Service Account Access

```bash
# Test from inside the container (if you have shell access)
# Or check logs for authentication errors
```

## Expected Behavior

### With Secret Manager (Cloud Run Production)

1. Cloud Run mounts secret → Sets `GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/google-application-credentials` (or similar)
2. Entrypoint script runs → Sees `GOOGLE_APPLICATION_CREDENTIALS` is already set
3. Logs show: `"GOOGLE_APPLICATION_CREDENTIALS already set to: /etc/secrets/google-application-credentials"`
4. Application uses the mounted secret file ✅

### Without Secret Manager (File in Image)

1. Entrypoint script runs → Checks if `GOOGLE_APPLICATION_CREDENTIALS` is set
2. Not set → Looks for service account file at `/app/helpy-proto-1-21070ce3141d.json`
3. File found → Sets `GOOGLE_APPLICATION_CREDENTIALS=/app/helpy-proto-1-21070ce3141d.json`
4. Logs show: `"Set GOOGLE_APPLICATION_CREDENTIALS=/app/helpy-proto-1-21070ce3141d.json"`
5. Application uses the file in the image ✅

## Current Configuration Analysis

Based on your `cloudbuild.yaml`:

- ✅ Uses Secret Manager: `--set-secrets "GOOGLE_APPLICATION_CREDENTIALS=${_GOOGLE_APPLICATION_CREDENTIALS_SECRET}:latest"`
- ✅ Default secret name: `google-application-credentials`
- ✅ Entrypoint script handles both Secret Manager and file-based approaches

## Verification Checklist

- [ ] Secret `google-application-credentials` exists in Secret Manager
- [ ] Secret contains valid service account JSON
- [ ] Cloud Run service has permission to access the secret
- [ ] Cloud Run service account has `secretmanager.secretAccessor` role
- [ ] Logs show `GOOGLE_APPLICATION_CREDENTIALS` is set
- [ ] No authentication errors in application logs
