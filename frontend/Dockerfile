# syntax=docker/dockerfile:1
FROM node:20-alpine AS builder

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# Build-time environment variables (for local dev, can be overridden)
# These are used as fallback if runtime config is not available
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

ARG VITE_APP_ENV="production"
ENV VITE_APP_ENV=${VITE_APP_ENV}

RUN npm run build

FROM nginx:1.27-alpine AS runner

# Install shell utilities for the startup script
RUN apk add --no-cache bash

# Copy custom nginx configuration for SPA routing
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy build output to nginx html directory
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy runtime config injection script
COPY inject-runtime-config.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/inject-runtime-config.sh

# Create a default config.js (will be overwritten at runtime)
RUN echo 'window.__APP_CONFIG__ = window.__APP_CONFIG__ || {};' > /usr/share/nginx/html/config.js

# Copy .env file (required for Cloud Run deployment)
# The inject-runtime-config.sh script will load all environment variables from this file at startup
# Cloud Run environment variables (set via --set-env-vars) take precedence over .env file
# IMPORTANT: You must create a .env file in the frontend/ directory before building
# Example: cp env.example .env && edit .env with your values
COPY .env /app/.env

EXPOSE 8080

# Use the injection script as entrypoint
# It will inject env vars into config.js and then start nginx
CMD ["/usr/local/bin/inject-runtime-config.sh"]
