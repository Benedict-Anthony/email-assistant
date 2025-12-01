# Quick Manual Setup - Service Account on Cloud Run

## 🚀 Quick Setup (3 Commands)

### 1. Create Secret in Secret Manager

```bash
cd backend

# If secret doesn't exist, create it:
gcloud secrets create google-application-credentials \
    --data-file=helpy-proto-1-21070ce3141d.json \
    --replication-policy="automatic"

# OR if secret already exists, add new version:
gcloud secrets versions add google-application-credentials \
    --data-file=helpy-proto-1-21070ce3141d.json
```

### 2. Grant Cloud Run Access to Secret

```bash
PROJECT_NUMBER=$(gcloud projects describe $(gcloud config get-value project) --format="value(projectNumber)")
gcloud secrets add-iam-policy-binding google-application-credentials \
    --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"
```

### 3. Update Cloud Run Service

```bash
gcloud run services update email-assistant-api \
    --region us-west2 \
    --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=google-application-credentials:latest"
```

## ✅ Verify It's Working

```bash
# Check logs
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 50 | grep -A 5 "Service Account Configuration"
```

**You should see:**
```
Service Account Configuration:
  ✓ GOOGLE_APPLICATION_CREDENTIALS is already set (Cloud Run Secret Manager)
  Path: /etc/secrets/google-application-credentials
  ✓ Service account file exists at specified path
```

## 🔧 Or Use the Automated Script

```bash
cd backend
./setup-service-account.sh
```

The script does all 3 steps automatically!

## 📝 Custom Service/Region

If your service name or region is different:

```bash
# Set variables
export SERVICE_NAME="your-service-name"
export REGION="your-region"
export SA_FILE="path/to/your-service-account.json"

# Run script
./setup-service-account.sh
```

