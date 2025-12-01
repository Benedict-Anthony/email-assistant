# Frontend Build Instructions

## Before Building

**You must create a `.env` file in the `frontend/` directory before building the Docker image.**

### Quick Setup

```bash
cd frontend

# Create .env file from example
cp env.example .env

# Edit .env with your backend URL
nano .env  # or use your preferred editor
```

### Required .env File Content

```env
VITE_API_BASE_URL=https://your-backend-url.run.app
VITE_APP_ENV=production
```

### Then Build

```bash
# Build Docker image
docker build -t your-image-name .

# Or deploy via Cloud Build
gcloud builds submit --config=cloudbuild.yaml
```

## Why .env File is Required

The Dockerfile copies the `.env` file into the Docker image, and the `inject-runtime-config.sh` script loads it at container startup. This ensures all environment variables are available to the frontend application.

## Alternative: Use Cloud Run Environment Variables

If you don't want to include a `.env` file in the image, you can:

1. Create an empty `.env` file: `touch frontend/.env`
2. Build the image
3. Set environment variables in Cloud Run:
   ```bash
   gcloud run services update email-assistant-web \
       --region us-west2 \
       --update-env-vars "VITE_API_BASE_URL=https://your-backend.run.app,VITE_APP_ENV=production"
   ```

The `inject-runtime-config.sh` script will use Cloud Run environment variables if the `.env` file is empty.

