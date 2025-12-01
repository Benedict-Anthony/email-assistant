# Frontend Deployment Guide for Cloud Run

This guide covers deploying the Email Assistant frontend to Google Cloud Run.

## Prerequisites

1. **Google Cloud Project** with the following APIs enabled:
   - Cloud Run API
   - Cloud Build API
   - Container Registry API (or Artifact Registry)

2. **Backend API URL**: You need the URL of your deployed backend API service

3. **gcloud CLI** installed and authenticated:
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```

## Quick Start

For a quick deployment using the provided `cloudbuild.yaml`:

```bash
cd frontend

# Set the backend API URL (replace with your actual backend URL)
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_VITE_API_BASE_URL="https://email-assistant-api-XXXXX-uw.a.run.app"
```

**Note**: Replace `https://email-assistant-api-XXXXX-uw.a.run.app` with your actual backend Cloud Run service URL.

## Setup Steps

### 1. Get Your Backend API URL

First, get the URL of your deployed backend service:

```bash
# Get backend service URL
gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)'
```

This will output something like: `https://email-assistant-api-XXXXX-uw.a.run.app`

### 2. Deploy Using Cloud Build

#### Option A: Using cloudbuild.yaml (Recommended)

```bash
cd frontend

# Set substitution variables
BACKEND_URL=$(gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)')

gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}"
```

#### Option B: Manual Docker Build and Deploy

```bash
cd frontend

# Get backend URL
BACKEND_URL=$(gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)')

# Build the image with backend URL
docker build \
    -t gcr.io/YOUR_PROJECT_ID/email-assistant-web \
    --build-arg VITE_API_BASE_URL="${BACKEND_URL}" \
    .

# Push to Container Registry
docker push gcr.io/YOUR_PROJECT_ID/email-assistant-web

# Deploy to Cloud Run
gcloud run deploy email-assistant-web \
    --image gcr.io/YOUR_PROJECT_ID/email-assistant-web \
    --region us-west2 \
    --platform managed \
    --allow-unauthenticated \
    --port 8080 \
    --memory 256Mi \
    --cpu 1 \
    --timeout 60 \
    --max-instances 10
```

### 3. Verify Deployment

```bash
# Get the service URL
gcloud run services describe email-assistant-web \
    --region us-west2 \
    --format 'value(status.url)'

# Open in browser
# The URL will be something like: https://email-assistant-web-XXXXX-uw.a.run.app
```

## Environment Variables

The frontend supports both **build-time** and **runtime** environment variables:

| Variable | Description | Required | Default | When Used |
|----------|-------------|----------|----------|-----------|
| `VITE_API_BASE_URL` | Backend API base URL (without `/api/v1`) | Yes | `http://localhost:8000` | Both |
| `VITE_APP_ENV` | Application environment | No | `development` | Both |

### Local Development

For local development, create a `.env.local` file in the `frontend/` directory:

```bash
# .env.local
VITE_API_BASE_URL=http://localhost:8000
VITE_APP_ENV=development
```

Vite automatically loads `.env.local` files. See `.env.example` for a template.

### Cloud Run Deployment

For Cloud Run, environment variables are set at **runtime** (not build-time). The container startup script injects them into the app:

```bash
# Set via Cloud Run --set-env-vars
VITE_API_BASE_URL=https://email-assistant-api-XXXXX-uw.a.run.app
VITE_APP_ENV=production
```

**Important**: The backend URL should be set without a trailing slash and without the `/api/v1` path:

- ✅ Correct: `https://email-assistant-api-XXXXX-uw.a.run.app`
- ❌ Wrong: `https://email-assistant-api-XXXXX-uw.a.run.app/`
- ❌ Wrong: `https://email-assistant-api-XXXXX-uw.a.run.app/api/v1`

The frontend code automatically appends `/api/v1` to the base URL.

### How It Works

1. **Local Development**: Vite reads `.env.local` and injects variables via `import.meta.env`
2. **Cloud Run**: Environment variables are injected at container startup into `config.js`, which is loaded before the app
3. **Fallback**: The app checks runtime config first, then falls back to build-time config

## Cloud Run Configuration

### Resource Limits

- **Memory**: 256Mi (sufficient for a static React app served by nginx)
- **CPU**: 1 vCPU (minimum, sufficient for static content)
- **Timeout**: 60 seconds (sufficient for serving static files)
- **Max Instances**: 10 (adjust based on traffic)

### Scaling

Cloud Run automatically scales based on request volume. For a static frontend:
- **Min Instances**: 0 (to save costs when not in use)
- **Max Instances**: 10+ (adjust based on expected traffic)

### Security

1. **CORS**: Ensure your backend API has CORS configured to allow requests from your frontend domain
2. **Authentication**: Use `--no-allow-unauthenticated` if you want to restrict access
3. **Custom Domain**: You can map a custom domain to your Cloud Run service

## Updating the Frontend

To update the frontend after code changes:

```bash
cd frontend

# Get current backend URL (if it hasn't changed)
BACKEND_URL=$(gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)')

# Rebuild and redeploy
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}"
```

## Updating Backend URL

If your backend URL changes, you need to rebuild the frontend:

```bash
cd frontend

# Build with new backend URL
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_VITE_API_BASE_URL="https://new-backend-url.run.app"
```

## Troubleshooting

### Frontend Can't Connect to Backend

1. **Check Backend URL**: Verify the `VITE_API_BASE_URL` is correct
2. **Check CORS**: Ensure backend allows requests from frontend domain
3. **Check Browser Console**: Look for CORS or network errors
4. **Verify Backend is Running**: Test backend URL directly in browser

### Build Fails

1. **Check Build Logs**: `gcloud builds log <BUILD_ID>`
2. **Verify Dockerfile**: Ensure all dependencies are in `package.json`
3. **Check Node Version**: Dockerfile uses Node 20

### 404 Errors on Routes

This is normal for SPAs. The nginx configuration handles this by serving `index.html` for all routes. If you see 404s:
1. Verify `nginx.conf` is copied correctly
2. Check that the build output is in `/usr/share/nginx/html`

### Performance Issues

1. **Enable CDN**: Consider using Cloud CDN for better performance
2. **Increase Memory**: If needed, increase to 512Mi
3. **Enable Min Instances**: Set `--min-instances=1` to avoid cold starts

## Cost Optimization

1. **Min Instances**: Keep at 0 for development, 1 for production (if needed)
2. **Memory**: 256Mi is usually sufficient for static content
3. **CDN**: Use Cloud CDN for better caching and lower costs
4. **Custom Domain**: Use your own domain with Cloud Run

## Custom Domain Setup

To use a custom domain:

```bash
# Map custom domain
gcloud run domain-mappings create \
    --service email-assistant-web \
    --domain yourdomain.com \
    --region us-west2
```

Then follow the DNS configuration instructions provided by the command.

## Monitoring

- **Cloud Run Metrics**: View in Cloud Console under Cloud Run > Metrics
- **Logs**: `gcloud run services logs read email-assistant-web --region us-west2`
- **Error Reporting**: Automatically enabled for unhandled exceptions

## Architecture

```
User Request
    ↓
Cloud Run (Frontend)
    ↓
Nginx (Static Files)
    ↓
React App (Browser)
    ↓
API Calls → Backend Cloud Run Service
```

The frontend is a static React SPA served by nginx. All API calls are made from the browser directly to the backend Cloud Run service.

