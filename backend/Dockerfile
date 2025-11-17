# syntax=docker/dockerfile:1
FROM python:3.11-slim AS base

ARG SERVICE_ACCOUNT_FILE=service-account.json

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GOOGLE_APPLICATION_CREDENTIALS=/app/${SERVICE_ACCOUNT_FILE}

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install --no-install-recommends -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy environment configuration (expects .env and service account key in build context)
COPY .env .env
COPY ${SERVICE_ACCOUNT_FILE} /app/${SERVICE_ACCOUNT_FILE}

# Copy application code
COPY app ./app

# Expose Cloud Run port
EXPOSE 8080

# Default environment variables
ENV PORT=8080

# Run the FastAPI application
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]

