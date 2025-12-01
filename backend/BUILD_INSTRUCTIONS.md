# Docker Build Instructions

## Required Files

Before building, ensure these files exist in the same directory as your Dockerfile:

- ✅ `docker-entrypoint.sh` - Entrypoint script (REQUIRED)
- ✅ `helpy-proto-1-e684418306a0.json` - Service account file (or specify via build arg)
- ✅ `.env` - Environment variables file (REQUIRED)
- ✅ `requirements.txt` - Python dependencies
- ✅ `app/` - Application code directory

## Build Command

### Option 1: Use Default Service Account File Name

If your service account file is `helpy-proto-1-e684418306a0.json`:

```bash
docker build -t europe-docker.pkg.dev/helpy-proto-1/helpy/helpy-api:v4 .
```

### Option 2: Specify Service Account File via Build Arg

```bash
docker build \
  --build-arg SERVICE_ACCOUNT_FILE=helpy-proto-1-e684418306a0.json \
  -t europe-docker.pkg.dev/helpy-proto-1/helpy/helpy-api:v4 .
```

## Missing docker-entrypoint.sh?

If you deleted `docker-entrypoint.sh`, you need to restore it. The file is in your repository at `backend/docker-entrypoint.sh`.

You can copy it from your local repo or recreate it from the repository.

## Quick Verification

Check required files exist:

```bash
ls -la docker-entrypoint.sh
ls -la helpy-proto-1-e684418306a0.json
ls -la .env
```

All should exist before building.
