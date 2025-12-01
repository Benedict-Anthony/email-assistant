# Verify Service Account JSON Loading on Cloud Run

## How Service Account Credentials Are Loaded

Your backend supports **two methods** for loading service account credentials:

### Method 1: Cloud Run Secret Manager (Recommended for Production) ✅

**How it works:**
1. **Cloud Run mounts the secret** as a file (usually at `/etc/secrets/google-application-credentials`)
2. **Cloud Run sets environment variable**: `GOOGLE_APPLICATION_CREDENTIALS` points to the mounted file
3. **Entrypoint script detects**: `GOOGLE_APPLICATION_CREDENTIALS` is already set → uses it

**Configuration in `cloudbuild.yaml`:**
```yaml
--set-secrets
- "GOOGLE_APPLICATION_CREDENTIALS=${_GOOGLE_APPLICATION_CREDENTIALS_SECRET}:latest"
```

### Method 2: Service Account File in Docker Image (Local Dev)

**How it works:**
1. **Dockerfile copies** service account JSON file: `helpy-proto-1-21070ce3141d.json` → `/app/helpy-proto-1-21070ce3141d.json`
2. **Entrypoint script checks**: `GOOGLE_APPLICATION_CREDENTIALS` not set → looks for file at `/app/helpy-proto-1-21070ce3141d.json`
3. **File found** → Sets `GOOGLE_APPLICATION_CREDENTIALS=/app/helpy-proto-1-21070ce3141d.json`

## Verification Steps

### 1. Check Cloud Run Service Configuration

```bash
# Check if secret is configured
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format="yaml(spec.template.spec.containers[0].env)"

# Check secret mounts
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format="yaml(spec.template.spec.containers[0].volumeMounts)"
```

### 2. Check Container Logs

```bash
# View recent logs
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 100
```

**Look for these messages:**

#### ✅ Success with Secret Manager:
```
Service Account Configuration:
  ✓ GOOGLE_APPLICATION_CREDENTIALS is already set (Cloud Run Secret Manager)
  Path: /etc/secrets/google-application-credentials
  ✓ Service account file exists at specified path
```

#### ✅ Success with File-based:
```
Service Account Configuration:
  ✓ Service account file found at: /app/helpy-proto-1-21070ce3141d.json
  ✓ Set GOOGLE_APPLICATION_CREDENTIALS=/app/helpy-proto-1-21070ce3141d.json
```

#### ❌ Failure:
```
Service Account Configuration:
  ⚠️  Warning: No service account credentials found
  - GOOGLE_APPLICATION_CREDENTIALS is not set
  - Service account file not found at: /app/helpy-proto-1-21070ce3141d.json
```

### 3. Check Environment Variables in Logs

```bash
# Check the environment check output
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 50 | grep -A 10 "Environment check"
```

**Should show:**
```
Environment check:
  ✓ GOOGLE_APPLICATION_CREDENTIALS is set
```

### 4. Verify Secret Manager Setup

```bash
# List all secrets
gcloud secrets list

# Check if google-application-credentials secret exists
gcloud secrets describe google-application-credentials

# Check secret permissions
gcloud secrets get-iam-policy google-application-credentials

# Check Cloud Run service account
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format="value(spec.template.spec.serviceAccountName)"
```

### 5. Test Authentication (Python)

You can test if credentials are working by checking logs for authentication errors:

```bash
# Look for credential errors
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 200 | grep -i "credential\|auth\|service.*account"
```

## Current Setup Analysis

Based on your configuration:

### ✅ Dockerfile
- **Line 34**: Copies service account file: `COPY ${SERVICE_ACCOUNT_FILE} /app/${SERVICE_ACCOUNT_FILE}`
- This provides a fallback if Secret Manager is not used

### ✅ docker-entrypoint.sh
- **Lines 57-85**: Handles both Secret Manager and file-based approaches
- **Priority order:**
  1. Uses `GOOGLE_APPLICATION_CREDENTIALS` if already set (Secret Manager)
  2. Falls back to file at `/app/helpy-proto-1-21070ce3141d.json` if file exists
  3. Shows warning if neither is available

### ✅ cloudbuild.yaml
- **Line 47-48**: Uses Secret Manager: `--set-secrets "GOOGLE_APPLICATION_CREDENTIALS=${_GOOGLE_APPLICATION_CREDENTIALS_SECRET}:latest"`
- **Default secret name**: `google-application-credentials`

## Troubleshooting

### Problem: "GOOGLE_APPLICATION_CREDENTIALS is not set"

**Solutions:**
1. **Check Secret Manager is configured:**
   ```bash
   gcloud run services update email-assistant-api \
       --region us-west2 \
       --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=google-application-credentials:latest"
   ```

2. **Check service account has permission:**
   ```bash
   # Grant access to Cloud Run service account
   gcloud secrets add-iam-policy-binding google-application-credentials \
       --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
       --role="roles/secretmanager.secretAccessor"
   ```

3. **Verify secret exists:**
   ```bash
   gcloud secrets describe google-application-credentials
   ```

### Problem: Secret file not found at path

**Check the actual mount path:**
```bash
# Cloud Run logs will show the path
gcloud run services logs read email-assistant-api \
    --region us-west2 | grep "GOOGLE_APPLICATION_CREDENTIALS"
```

### Problem: Authentication errors

If you see authentication errors despite `GOOGLE_APPLICATION_CREDENTIALS` being set:

1. **Verify JSON is valid:**
   ```bash
   # Check secret content (if you have access)
   gcloud secrets versions access latest --secret="google-application-credentials" | python3 -m json.tool
   ```

2. **Check service account has required roles:**
   - Vertex AI User
   - Any other roles your application needs

## Summary

✅ **Your setup supports both methods:**
- **Cloud Run Secret Manager** (recommended for production)
- **File-based** (fallback for local dev)

✅ **Entrypoint script automatically:**
- Detects if Secret Manager is used (via `GOOGLE_APPLICATION_CREDENTIALS` env var)
- Falls back to file-based approach if needed
- Provides clear logging for debugging

✅ **To verify it's working:**
- Check Cloud Run logs for "Service Account Configuration" messages
- Look for `✓ GOOGLE_APPLICATION_CREDENTIALS is set` in environment check
- Test actual API calls that require authentication

