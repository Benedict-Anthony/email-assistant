# Cloud Run Deployment Setup

## Overview

Both backend and frontend are configured to load all environment variables from `.env` files that are copied into the Docker images. The Docker entrypoint scripts load these variables at container startup.

## Quick Start

### Backend Deployment

1. **Create `.env` file in `backend/` directory**:
   ```bash
   cd backend
   cp env.example .env
   # Edit .env with your actual values
   ```

2. **Build and deploy**:
   ```bash
   gcloud builds submit --config=cloudbuild.yaml
   ```

### Frontend Deployment

1. **Create `.env` file in `frontend/` directory**:
   ```bash
   cd frontend
   cp env.example .env
   # Edit .env with your backend URL
   ```

2. **Build and deploy**:
   ```bash
   BACKEND_URL=$(gcloud run services describe email-assistant-api --region us-west2 --format 'value(status.url)')
   gcloud builds submit --config=cloudbuild.yaml --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}"
   ```

## How Environment Variables Are Loaded

### Backend

1. `.env` file is copied into Docker image at build time
2. Container starts → `docker-entrypoint.sh` runs
3. Entrypoint script loads all variables from `/app/.env` into `os.environ`
4. Python app reads from `os.environ` via Pydantic Settings

### Frontend

1. `.env` file is copied into Docker image at build time
2. Container starts → `inject-runtime-config.sh` runs
3. Script loads variables from `/app/.env` and injects into `config.js`
4. React app reads from `window.__APP_CONFIG__`

## Required Environment Variables

### Backend (.env)

- `MONGODB_URL` - MongoDB connection string
- `MONGODB_DB` - Database name
- `GOOGLE_CLOUD_PROJECT` - GCP project ID
- `VERTEX_AI_LOCATION` - Vertex AI region
- `GOOGLE_OAUTH2_CLIENT_ID` - OAuth2 client ID
- `GOOGLE_OAUTH2_CLIENT_SECRET` - OAuth2 client secret
- `GOOGLE_OAUTH2_REDIRECT_URI` - OAuth2 callback URL
- `FRONTEND_URL` - Frontend application URL

### Frontend (.env)

- `VITE_API_BASE_URL` - Backend API URL (without /api/v1)
- `VITE_APP_ENV` - Application environment (production/development)

## Priority Order

1. **Cloud Run Environment Variables** (set via `--set-env-vars`) - Highest
2. **`.env` file** (loaded by entrypoint script) - Fallback
3. **Field defaults** - Lowest

## Security

- Never commit `.env` files to git (add to `.gitignore`)
- Use `env.example` files as templates
- For production secrets, consider using Cloud Run Secret Manager

