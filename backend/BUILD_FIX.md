# Docker Build Fix

## Issue

Your Docker build is failing because:

1. **Service account file name mismatch**: Dockerfile expects `helpy-proto-1-21070ce3141d.json` but you have `helpy-proto-1-e684418306a0.json`
2. **Missing docker-entrypoint.sh**: The file was deleted but is required by the Dockerfile

## Solution

### Option 1: Build with Build Arg (Recommended)

Build with the correct service account file name:

```bash
docker build \
  --build-arg SERVICE_ACCOUNT_FILE=helpy-proto-1-e684418306a0.json \
  -t europe-docker.pkg.dev/helpy-proto-1/helpy/helpy-api:v4 .
```

### Option 2: Rename Your Service Account File

Rename your service account file to match the Dockerfile default:

```bash
mv helpy-proto-1-e684418306a0.json helpy-proto-1-21070ce3141d.json
docker build -t europe-docker.pkg.dev/helpy-proto-1/helpy/helpy-api:v4 .
```

### Option 3: Update Dockerfile Default

I've updated the default in the Dockerfile to match your file. You still need to:

1. **Get docker-entrypoint.sh back**:
   ```bash
   # Copy it from your local repo or recreate it
   # The file should be in backend/docker-entrypoint.sh
   ```

2. **Ensure .env file exists**:
   ```bash
   # Create .env file with your environment variables
   cp env.example .env
   # Edit .env with your values
   ```

## Required Files for Build

Before building, make sure you have:

- ✅ `docker-entrypoint.sh` - Entrypoint script (required)
- ✅ `helpy-proto-1-e684418306a0.json` - Service account file (or specify via --build-arg)
- ✅ `.env` - Environment variables file (required)
- ✅ `requirements.txt` - Python dependencies
- ✅ `app/` - Application code directory

## Quick Fix Command

If you're in Cloud Shell and have the correct file names:

```bash
# Build with explicit service account file
docker build \
  --build-arg SERVICE_ACCOUNT_FILE=helpy-proto-1-e684418306a0.json \
  -t europe-docker.pkg.dev/helpy-proto-1/helpy/helpy-api:v4 .
```

## Verify Files Exist

```bash
# Check required files
ls -la docker-entrypoint.sh
ls -la helpy-proto-1-e684418306a0.json
ls -la .env
ls -la requirements.txt
```

All of these should exist before building.

