# syntax=docker/dockerfile:1
FROM python:3.11-slim AS base

ARG SERVICE_ACCOUNT_FILE=helpy-proto-1-e684418306a0.json
# You can override this at build time: docker build --build-arg SERVICE_ACCOUNT_FILE=your-file.json
ARG BUILD_ENV=production

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install --no-install-recommends -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy entrypoint script that loads .env file and handles service account credentials
# This script loads environment variables from .env file if it exists
# Cloud Run environment variables take precedence over .env file values
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Copy service account file from build context (if it exists)
# IMPORTANT: The file must be in the same directory as Dockerfile or copied there before build
# The docker-entrypoint.sh script will automatically set GOOGLE_APPLICATION_CREDENTIALS to point to this file
# Note: GOOGLE_APPLICATION_CREDENTIALS is set by docker-entrypoint.sh at container startup
# We don't set it as ENV here to avoid security warnings - the entrypoint script handles it
# Usage: docker build --build-arg SERVICE_ACCOUNT_FILE=your-file.json
COPY ${SERVICE_ACCOUNT_FILE} /app/${SERVICE_ACCOUNT_FILE}

# Copy .env file (required for Cloud Run deployment with .env file approach)
# The docker-entrypoint.sh script will load all environment variables from this file at startup
# Cloud Run environment variables (set via --set-env-vars) take precedence over .env file
# IMPORTANT: You must have a .env file in the backend/ directory before building
COPY .env /app/.env

# Copy application code
COPY app ./app

# Expose Cloud Run port
EXPOSE 8080

# Health check endpoint
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT}/')" || exit 1

# Use entrypoint script
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]

# Run the FastAPI application
# Cloud Run sets PORT environment variable automatically
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
