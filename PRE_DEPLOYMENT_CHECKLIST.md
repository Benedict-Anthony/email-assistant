# Pre-Deployment Checklist

## ✅ All Changes Complete

### Backend Configuration

- ✅ **Rolled back hardcoded OAuth2 values** - All values now loaded from `.env` file
- ✅ **Updated config.py** - Reads from `.env` file loaded by Docker entrypoint
- ✅ **Updated docker-entrypoint.sh** - Loads all environment variables from `/app/.env` at startup
- ✅ **Updated Dockerfile** - Copies `.env` file into Docker image
- ✅ **Created env.example** - Template file for backend environment variables

### Frontend Configuration

- ✅ **Updated inject-runtime-config.sh** - Loads `.env` file at container startup
- ✅ **Updated Dockerfile** - Copies `.env` file into Docker image
- ✅ **Created env.example** - Template file for frontend environment variables

## Required Files

### Before Building Docker Images

1. **Backend**: Create `backend/.env` file from `backend/env.example`
2. **Frontend**: Create `frontend/.env` file from `frontend/env.example`

## Deployment Steps

### 1. Prepare Environment Files

**Backend**:
```bash
cd backend
cp env.example .env
# Edit .env with your production values
```

**Frontend**:
```bash
cd frontend
cp env.example .env
# Edit .env with your backend URL
```

### 2. Deploy Backend

```bash
cd backend
gcloud builds submit --config=cloudbuild.yaml \
    --substitutions=_MONGODB_URL="your_mongodb_url",_MONGODB_DB="helpy-database"
```

### 3. Deploy Frontend

```bash
cd frontend
BACKEND_URL=$(gcloud run services describe email-assistant-api \
    --region us-west2 \
    --format 'value(status.url)')

# Update .env with backend URL
echo "VITE_API_BASE_URL=${BACKEND_URL}" > .env
echo "VITE_APP_ENV=production" >> .env

gcloud builds submit --config=cloudbuild.yaml \
    --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}"
```

## How It Works

### Backend
1. `.env` file is copied into Docker image at build time
2. Container starts → `docker-entrypoint.sh` executes
3. Entrypoint script loads `/app/.env` file and exports all variables
4. Python application reads from `os.environ` via Pydantic Settings

### Frontend
1. `.env` file is copied into Docker image at build time
2. Container starts → `inject-runtime-config.sh` executes
3. Script loads `/app/.env` file and injects values into `config.js`
4. React app reads from `window.__APP_CONFIG__`

## Verification

After deployment, check logs:
```bash
# Backend logs
gcloud run services logs read email-assistant-api --region us-west2 --limit 50

# Should see:
# "Loading environment variables from /app/.env..."
# "✓ Loaded: VARIABLE_NAME"

# Frontend logs
gcloud run services logs read email-assistant-web --region us-west2 --limit 50

# Should see:
# "Loading environment variables from /app/.env..."
# "✓ Loaded from .env: VARIABLE_NAME"
```

## Ready for Deployment! 🚀

All configuration is now set up to load environment variables from `.env` files through Docker.

