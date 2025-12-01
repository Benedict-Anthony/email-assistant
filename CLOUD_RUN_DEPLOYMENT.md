# Cloud Run Deployment Guide

This guide explains how to deploy both backend and frontend to Google Cloud Run with environment variables loaded from `.env` files.

## Overview

Both services load environment variables from `.env` files that are copied into the Docker images. The Docker entrypoint scripts load these variables at container startup, which makes them available to the applications.

## Backend Deployment

### 1. Create Backend .env File

Create a `.env` file in the `backend/` directory with all required variables:

```bash
cd backend
cp .env.example .env
# Edit .env with your actual values
```

Example `.env` file:

```env
MONGODB_URL=mongodb://user:pass@...firestore.goog:443/helpy-database?loadBalanced=true&tls=true
MONGODB_DB=helpy-database
GOOGLE_CLOUD_PROJECT=your-project-id
VERTEX_AI_LOCATION=us-central1
GOOGLE_OAUTH2_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_OAUTH2_CLIENT_SECRET=your-client-secret
GOOGLE_OAUTH2_REDIRECT_URI=https://your-api-url.run.app/api/v1/oauth2/callback
FRONTEND_URL=https://your-frontend-url.run.app/
```

### 2. Build and Deploy Backend

```bash
cd backend

# Build and deploy using Cloud Build
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_MONGODB_URL="your_mongodb_url",_MONGODB_DB="helpy-database"
```

**Note**: The `.env` file will be copied into the Docker image during the build. All environment variables from the `.env` file will be loaded by `docker-entrypoint.sh` at container startup.

### 3. Alternative: Use Cloud Run Environment Variables

If you prefer not to include the `.env` file in the Docker image, you can set environment variables directly in Cloud Run:

```bash
gcloud run services update email-assistant-api \
    --region us-west2 \
    --update-env-vars "MONGODB_URL=...,MONGODB_DB=...,GOOGLE_OAUTH2_CLIENT_ID=..."
```

Cloud Run environment variables take precedence over values in the `.env` file.

## Frontend Deployment

### 1. Create Frontend .env File

Create a `.env` file in the `frontend/` directory:

```bash
cd frontend
cp .env.example .env
# Edit .env with your actual backend URL
```

Example `.env` file:

```env
VITE_API_BASE_URL=https://helpy-api-47136482199.europe-west1.run.app
VITE_APP_ENV=production
```

### 2. Deploy Frontend

```bash
cd frontend

# First, get your backend URL
BACKEND_URL=$(gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)')

# Update .env file with backend URL (or use build arg)
echo "VITE_API_BASE_URL=${BACKEND_URL}" > .env
echo "VITE_APP_ENV=production" >> .env

# Build and deploy
gcloud builds submit \
    --config=cloudbuild.yaml \
    --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}"
```

**Note**: The `inject-runtime-config.sh` script loads the `.env` file at container startup and injects the values into the frontend configuration.

## How It Works

### Backend Flow

1. Docker build copies `.env` file into `/app/.env` in the container
2. Container starts and `docker-entrypoint.sh` runs
3. Entrypoint script loads all variables from `/app/.env` into `os.environ`
4. Python application starts and reads from `os.environ` via Pydantic Settings
5. All environment variables are available to the application

### Frontend Flow

1. Docker build copies `.env` file into `/app/.env` in the container
2. Container starts and `inject-runtime-config.sh` runs
3. Script loads variables from `/app/.env` and injects them into `config.js`
4. Frontend application loads configuration from `window.__APP_CONFIG__`
5. All environment variables are available to the React app

## Priority Order

For both services:

1. **Cloud Run Environment Variables** (set via `--set-env-vars`) - **HIGHEST PRIORITY**
2. **`.env` file** (loaded by entrypoint script) - **FALLBACK**
3. **Field defaults** - **LOWEST PRIORITY**

## Security Notes

1. **Never commit `.env` files** to version control
2. **Add `.env` to `.gitignore`**:
   ```
   .env
   .env.local
   .env.production
   ```
3. **Use Secret Manager** for sensitive values in production (e.g., `GOOGLE_APPLICATION_CREDENTIALS`)
4. **Cloud Run Secret Manager** is recommended for secrets instead of `.env` files

## Troubleshooting

### Environment Variables Not Loading

1. **Check if `.env` file exists** in the container:

   ```bash
   gcloud run services logs read email-assistant-api --region us-west2
   # Look for "Loading environment variables from /app/.env..."
   ```

2. **Verify `.env` file format**:

   - Use `KEY=value` format (no spaces around `=`)
   - No quotes needed (they're stripped automatically)
   - One variable per line

3. **Check entrypoint script logs**:
   ```bash
   # Should see: "✓ Loaded: VARIABLE_NAME" for each variable
   ```

### Variables Not Taking Effect

1. **Clear Cloud Run environment variables** if they conflict:

   ```bash
   gcloud run services update email-assistant-api \
       --region us-west2 \
       --clear-env-vars
   ```

2. **Rebuild Docker image** after changing `.env` file:
   ```bash
   gcloud builds submit --config=cloudbuild.yaml
   ```

## Verification

### Check Backend Environment Variables

```bash
# Check logs for environment check
gcloud run services logs read email-assistant-api \
    --region us-west2 \
    --limit 50 | grep "Environment check"
```

### Check Frontend Configuration

1. Open your frontend URL in browser
2. Open Browser DevTools → Console
3. Run: `console.log(window.__APP_CONFIG__)`
4. Should see your configuration values

## Next Steps

1. ✅ Create `.env` files for both backend and frontend
2. ✅ Build and deploy backend service
3. ✅ Update frontend `.env` with backend URL
4. ✅ Build and deploy frontend service
5. ✅ Test both services and verify environment variables are loaded
