# Backend Deployment Guide for Cloud Run

This guide covers deploying the Email Assistant backend API to Google Cloud Run.

## Prerequisites

1. **Google Cloud Project** with the following APIs enabled:

   - Cloud Run API
   - Cloud Build API
   - Container Registry API (or Artifact Registry)
   - Secret Manager API
   - Vertex AI API
   - Firestore API (MongoDB API)

2. **Service Account** with required permissions:

   - Cloud Run Admin
   - Secret Manager Secret Accessor
   - Vertex AI User
   - Firestore User

3. **gcloud CLI** installed and authenticated:

   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```

## File Structure

Your project should be structured as follows:

### Option 1: Recommended Structure (All files in backend-api/)

```
helpy-assistant/
├── backend-api/
│   ├── app/
│   │   └── (your application code)
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── helpy-proto-1-21070ce3141d.json  ← Move JSON file here
│   └── .env (optional, for local dev)
└── (other files)
```

**To set up this structure:**

```bash
cd helpy-assistant
# Move JSON file into backend-api
mv helpy-proto-1-21070ce3141d.json backend-api/
# Build from backend-api directory
cd backend-api
docker build -t us-west2-docker.pkg.dev/helpy-proto-1/proto-artifacts/proto-api:v1 .
```

### Option 2: Build from Parent Directory

If you prefer to keep the JSON file in the root, build from the parent directory:

```
helpy-assistant/
├── backend-api/
│   ├── app/
│   ├── Dockerfile
│   └── requirements.txt
├── helpy-proto-1-21070ce3141d.json  ← Keep here
└── requirements.txt
```

**Build command:**

```bash
cd helpy-assistant
docker build -f backend-api/Dockerfile \
  --build-arg SERVICE_ACCOUNT_FILE=helpy-proto-1-21070ce3141d.json \
  -t us-west2-docker.pkg.dev/helpy-proto-1/proto-artifacts/proto-api:v1 \
  .
```

**Note:** You'll need to update the Dockerfile COPY paths for this approach.

## Quick Start

For a quick deployment, you can use the provided `cloudbuild.yaml`:

```bash
cd backend-api

# Set required substitution variables
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_MONGODB_URL="your_mongodb_connection_string",_MONGODB_DB=helpy-database
```

**Important**: For Cloud Run builds, the Dockerfile expects `.env` and `helpy-proto-1-21070ce3141d.json` files to exist in the build context. These can be empty placeholders since Cloud Run uses `--set-env-vars` and `--set-secrets` at runtime.

**Quick Fix**: Before building, run:

```bash
# Create empty placeholder files
touch .env
echo '{}' > helpy-proto-1-21070ce3141d.json

# Or use the helper script
./prepare-cloudrun-build.sh
```

Then build normally:

```bash
docker build -t us-west2-docker.pkg.dev/helpy-proto-1/proto-artifacts/proto-api:v1 .
```

## Setup Steps

### 1. Store Service Account Credentials in Secret Manager

Instead of copying the JSON file into the Docker image, we'll use Secret Manager for better security:

```bash
# Create the secret
gcloud secrets create google-application-credentials \
    --project=YOUR_PROJECT_ID \
    --data-file=path/to/your/helpy-proto-1-21070ce3141d.json

# Grant Cloud Run access to the secret
gcloud secrets add-iam-policy-binding google-application-credentials \
    --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"
```

**Alternative**: You can also attach a service account to the Cloud Run service using Workload Identity (recommended for production).

### 2. Set Up Environment Variables

Create a `.env.production` file or set these in Cloud Run:

```bash
# Required
MONGODB_URL=your_mongodb_connection_string
MONGODB_DB=helpy-database
GOOGLE_CLOUD_PROJECT=your-project-id
VERTEX_AI_LOCATION=us-central1

# Optional
PORT=8080
```

### 3. Deploy Using Cloud Build

#### Option A: Using cloudbuild.yaml (Recommended)

```bash
cd backend-api

# Set substitution variables
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_REGION=us-west2,_MEMORY=512Mi,_CPU=1,_TIMEOUT=300,_MAX_INSTANCES=10,_MONGODB_URL="your_mongodb_url",_MONGODB_DB=helpy-database,_VERTEX_AI_LOCATION=us-central1,_GOOGLE_APPLICATION_CREDENTIALS_SECRET=google-application-credentials
```

#### Option B: Manual Docker Build and Deploy

```bash
cd backend-api

# Ensure required files exist (create placeholders if needed)
touch .env
echo '{}' > helpy-proto-1-21070ce3141d.json

# Build the image
docker build -t gcr.io/YOUR_PROJECT_ID/email-assistant-api \
    --build-arg SERVICE_ACCOUNT_FILE=helpy-proto-1-21070ce3141d.json .

# Push to Container Registry
docker push gcr.io/YOUR_PROJECT_ID/email-assistant-api

# Deploy to Cloud Run
gcloud run deploy email-assistant-api \
    --image gcr.io/YOUR_PROJECT_ID/email-assistant-api \
    --region us-west2 \
    --platform managed \
    --allow-unauthenticated \
    --port 8080 \
    --memory 512Mi \
    --cpu 1 \
    --timeout 300 \
    --max-instances 10 \
    --set-env-vars "MONGODB_URL=your_mongodb_url,MONGODB_DB=helpy-database,GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID,VERTEX_AI_LOCATION=us-central1,PORT=8080" \
    --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=google-application-credentials:latest"
```

### 4. Verify Deployment

```bash
# Get the service URL
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)'

# Test the health endpoint
curl https://YOUR_SERVICE_URL/
```

## Environment Variables Reference

| Variable                         | Description                                           | Required | Default          |
| -------------------------------- | ----------------------------------------------------- | -------- | ---------------- |
| `MONGODB_URL`                    | MongoDB connection string                             | Yes      | -                |
| `MONGODB_DB`                     | Database name                                         | Yes      | `helpy-database` |
| `GOOGLE_CLOUD_PROJECT`           | GCP Project ID                                        | Yes      | -                |
| `VERTEX_AI_LOCATION`             | Vertex AI region                                      | Yes      | `us-central1`    |
| `PORT`                           | Server port                                           | No       | `8080`           |
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to service account JSON (set via Secret Manager) | Yes      | -                |

## Cloud Run Configuration

### Resource Limits

- **Memory**: 512Mi (minimum), increase to 1Gi or 2Gi for production
- **CPU**: 1 vCPU (minimum)
- **Timeout**: 300 seconds (5 minutes) - adjust based on LLM response times
- **Max Instances**: 10 (adjust based on traffic)

### Scaling

Cloud Run automatically scales based on request volume. You can configure:

- Min instances: `--min-instances=1` (to avoid cold starts)
- Max instances: `--max-instances=10` (or higher for production)

### Security

1. **Service Account**: Attach a service account with minimal required permissions
2. **Secrets**: Use Secret Manager for sensitive credentials
3. **VPC**: Optionally connect to VPC for private resources
4. **Authentication**: Use `--no-allow-unauthenticated` for private APIs

## Troubleshooting

### Service Account Credentials Not Found

If you see `GOOGLE_APPLICATION_CREDENTIALS not set`:

1. Verify the secret exists: `gcloud secrets list`
2. Check IAM permissions on the secret
3. Verify `--set-secrets` flag in deployment command

### Connection Issues

1. Check Cloud Run logs: `gcloud run services logs read email-assistant-api --region us-west2`
2. Verify environment variables are set correctly
3. Test MongoDB connection string locally

### Performance Issues

1. Increase memory allocation (`--memory=1Gi` or `2Gi`)
2. Increase CPU allocation (`--cpu=2`)
3. Enable min instances to avoid cold starts
4. Check Vertex AI quota limits

## Updating the Service

To update the service after code changes:

```bash
# Rebuild and redeploy
gcloud builds submit --config=cloudbuild.yaml \
    --substitutions=_REGION=us-west2,_MONGODB_URL="...",...
```

Or update environment variables without rebuilding:

```bash
gcloud run services update email-assistant-api \
    --region us-west2 \
    --update-env-vars "MONGODB_URL=new_url"
```

## Monitoring

- **Cloud Run Metrics**: View in Cloud Console under Cloud Run > Metrics
- **Logs**: `gcloud run services logs read email-assistant-api --region us-west2`
- **Error Reporting**: Automatically enabled for unhandled exceptions

## Cost Optimization

1. Set appropriate min/max instances
2. Use request-based pricing (pay per request)
3. Configure appropriate timeout values
4. Monitor memory and CPU usage to right-size resources
