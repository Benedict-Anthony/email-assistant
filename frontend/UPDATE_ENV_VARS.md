# Update Frontend Environment Variables

## Step 1: Find Your Service Region

```bash
# List all Cloud Run services to find your frontend service
gcloud run services list

# Or get details of a specific service
gcloud run services describe email-assistant-web --region us-west2
```

## Step 2: Update Environment Variables

### Option A: If your service is in `us-west2`:

```bash
gcloud run services update email-assistant-web \
    --region us-west2 \
    --update-env-vars "VITE_API_BASE_URL=https://proto-api-47136482199.europe-west1.run.app,VITE_APP_ENV=production"
```

### Option B: If your service is in `europe-west1`:

```bash
gcloud run services update email-assistant-web \
    --region europe-west1 \
    --update-env-vars "VITE_API_BASE_URL=https://proto-api-47136482199.europe-west1.run.app,VITE_APP_ENV=production"
```

### Option C: Auto-detect region (run this first):

```bash
# Find the region automatically
REGION=$(gcloud run services list --filter="metadata.name:email-assistant-web" --format="value(metadata.labels.cloud.googleapis.com/location)" | head -1)

# Then update
gcloud run services update email-assistant-web \
    --region "${REGION}" \
    --update-env-vars "VITE_API_BASE_URL=https://proto-api-47136482199.europe-west1.run.app,VITE_APP_ENV=production"
```

## Step 3: Verify the Update

```bash
# Check environment variables
gcloud run services describe email-assistant-web \
    --region YOUR_REGION \
    --format="value(spec.template.spec.containers[0].env)"

# Check logs to see if config was injected
gcloud run services logs read email-assistant-web \
    --region YOUR_REGION \
    --limit 20
```

## Step 4: Test in Browser

1. Open your frontend URL
2. Open Browser DevTools (F12) → Console tab
3. You should see:
   ```
   Config.js loaded: {VITE_API_BASE_URL: "https://proto-api-47136482199.europe-west1.run.app", ...}
   Using runtime config from window.__APP_CONFIG__: ...
   App Config: {API_BASE_URL: "https://proto-api-47136482199.europe-west1.run.app", ...}
   ```

## Quick One-Liner (Auto-detect region)

```bash
REGION=$(gcloud run services list --filter="metadata.name:email-assistant-web" --format="value(metadata.labels.cloud.googleapis.com/location)" | head -1) && \
gcloud run services update email-assistant-web \
    --region "${REGION}" \
    --update-env-vars "VITE_API_BASE_URL=https://proto-api-47136482199.europe-west1.run.app,VITE_APP_ENV=production" && \
echo "✓ Updated! Region: ${REGION}"
```






