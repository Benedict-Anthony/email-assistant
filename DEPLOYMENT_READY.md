# ✅ Deployment Ready - Cloud Run Configuration

## Summary

Both backend and frontend have been configured to load all environment variables from `.env` files that are copied into Docker images and loaded at container startup via entrypoint scripts.

## ✅ Completed Changes

### Backend

1. **Rolled back hardcoded values** - All OAuth2 and configuration values removed from code
2. **Updated `app/core/config.py`** - Reads from `os.environ` (populated by Docker entrypoint)
3. **Updated `docker-entrypoint.sh`** - Loads `/app/.env` file and exports all variables at container startup
4. **Updated `Dockerfile`** - Copies `.env` file into Docker image at build time
5. **Created `backend/env.example`** - Template file with all required environment variables

### Frontend

1. **Updated `inject-runtime-config.sh`** - Loads `/app/.env` file at container startup
2. **Updated `Dockerfile`** - Copies `.env` file into Docker image at build time
3. **Created `frontend/env.example`** - Template file with required environment variables

## 📋 Deployment Process

### Step 1: Create .env Files

**Backend:**
```bash
cd backend
cp env.example .env
# Edit .env with your production values
```

**Frontend:**
```bash
cd frontend
cp env.example .env
# Edit .env with your backend URL
```

### Step 2: Deploy Backend

```bash
cd backend
gcloud builds submit --config=cloudbuild.yaml \
    --substitutions=_MONGODB_URL="your_mongodb_url",_MONGODB_DB="helpy-database"
```

### Step 3: Deploy Frontend

```bash
cd frontend

# Get backend URL
BACKEND_URL=$(gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)')

# Update .env with backend URL
echo "VITE_API_BASE_URL=${BACKEND_URL}" > .env
echo "VITE_APP_ENV=production" >> .env

# Deploy
gcloud builds submit --config=cloudbuild.yaml \
    --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}"
```

## 🔄 How Environment Variables Are Loaded

### Backend Flow

1. **Build time**: `.env` file is copied into Docker image as `/app/.env`
2. **Container startup**: `docker-entrypoint.sh` executes
3. **Entrypoint script**: Loads all variables from `/app/.env` and exports them to `os.environ`
4. **Python app**: Pydantic Settings reads from `os.environ`
5. **Result**: All variables from `.env` file are available to the application

### Frontend Flow

1. **Build time**: `.env` file is copied into Docker image as `/app/.env`
2. **Container startup**: `inject-runtime-config.sh` executes
3. **Script**: Loads variables from `/app/.env` and injects them into `/usr/share/nginx/html/config.js`
4. **React app**: Reads from `window.__APP_CONFIG__`
5. **Result**: All variables from `.env` file are available to the frontend

## 📝 Required Environment Variables

### Backend (.env)

```env
MONGODB_URL=your_mongodb_connection_string
MONGODB_DB=helpy-database
GOOGLE_CLOUD_PROJECT=your-project-id
VERTEX_AI_LOCATION=us-central1
GOOGLE_OAUTH2_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_OAUTH2_CLIENT_SECRET=your-client-secret
GOOGLE_OAUTH2_REDIRECT_URI=https://your-api-url.run.app/api/v1/oauth2/callback
FRONTEND_URL=https://your-frontend-url.run.app/
```

### Frontend (.env)

```env
VITE_API_BASE_URL=https://your-backend-url.run.app
VITE_APP_ENV=production
```

## 🔐 Priority Order

1. **Cloud Run Environment Variables** (set via `--set-env-vars`) - **Highest Priority**
2. **`.env` file** (loaded by entrypoint script) - **Fallback**
3. **Field defaults** - **Lowest Priority**

This means:
- If you set env vars in Cloud Run, they override `.env` file values
- If not set in Cloud Run, `.env` file values are used
- This gives you flexibility to override values without rebuilding

## ✅ Verification

After deployment, check the logs:

```bash
# Backend logs
gcloud run services logs read email-assistant-api --region us-west2 --limit 50

# Look for:
# "Loading environment variables from /app/.env..."
# "✓ Loaded from .env: VARIABLE_NAME"
# "Environment check:"
# "✓ VARIABLE_NAME is set"

# Frontend logs
gcloud run services logs read email-assistant-web --region us-west2 --limit 50

# Look for:
# "Loading environment variables from /app/.env..."
# "✓ Loaded from .env: VARIABLE_NAME"
# "Runtime config injected successfully"
```

## 🚀 Ready to Deploy!

All configuration is complete. Create your `.env` files and deploy!

