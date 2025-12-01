# Frontend Troubleshooting Guide

## Issue: App is using `http://localhost:8000` instead of Cloud Run backend URL

### Symptoms
- Browser console shows API calls to `http://localhost:8000/api/v1/...`
- App can't connect to backend
- Network errors in browser console

### Diagnosis Steps

1. **Check Cloud Run Environment Variables:**
   ```bash
   gcloud run services describe email-assistant-web \
       --region us-west2 \
       --format="value(spec.template.spec.containers[0].env)"
   ```

2. **Check Container Logs:**
   ```bash
   gcloud run services logs read email-assistant-web \
       --region us-west2 \
       --limit 50
   ```
   
   Look for:
   - "Runtime config injected successfully"
   - "VITE_API_BASE_URL: ..."
   - "Config.js contents:"

3. **Check Browser Console:**
   - Open browser DevTools (F12)
   - Check Console tab for:
     - "Config.js loaded: ..."
     - "Using runtime config from window.__APP_CONFIG__: ..."
     - "App Config: ..."

4. **Verify config.js is accessible:**
   - Open: `https://your-frontend-url.run.app/config.js`
   - Should see:
     ```javascript
     window.__APP_CONFIG__ = {
       VITE_API_BASE_URL: "https://your-backend-url.run.app",
       VITE_APP_ENV: "production",
     };
     ```

### Common Issues and Fixes

#### Issue 1: Environment Variables Not Set in Cloud Run

**Fix:**
```bash
gcloud run services update email-assistant-web \
    --region us-west2 \
    --update-env-vars "VITE_API_BASE_URL=https://proto-api-47136482199.europe-west1.run.app,VITE_APP_ENV=production"
```

#### Issue 2: Environment Variables Set But Not Applied

**Fix:** Redeploy the service (environment variables are applied at container startup):
```bash
# Trigger a new revision
gcloud run services update email-assistant-web \
    --region us-west2 \
    --no-traffic
```

#### Issue 3: config.js Not Being Generated

**Check logs for errors:**
```bash
gcloud run services logs read email-assistant-web --region us-west2 | grep -i "config\|error"
```

**Verify the script is executable:**
- The Dockerfile should have: `RUN chmod +x /usr/local/bin/inject-runtime-config.sh`

#### Issue 4: config.js Cached by Browser

**Fix:** Hard refresh the browser (Ctrl+Shift+R or Cmd+Shift+R)

**Or:** Clear browser cache

#### Issue 5: config.js Loads But Values Are Empty

**Check:** The environment variable might be empty or not set correctly.

**Fix:** Verify the variable name is exactly `VITE_API_BASE_URL` (case-sensitive)

### Manual Verification

1. **SSH into container (if possible) or check logs:**
   ```bash
   # Check if config.js exists and has content
   gcloud run services logs read email-assistant-web --region us-west2 | grep "Config.js contents"
   ```

2. **Test config.js endpoint:**
   ```bash
   curl https://your-frontend-url.run.app/config.js
   ```

3. **Check environment variables in container:**
   The startup script logs the values it reads. Check logs for:
   ```
   Runtime config injected successfully:
     VITE_API_BASE_URL: https://...
     VITE_APP_ENV: production
   ```

### Quick Fix Commands

**Set environment variables:**
```bash
BACKEND_URL="https://proto-api-47136482199.europe-west1.run.app"

gcloud run services update email-assistant-web \
    --region us-west2 \
    --update-env-vars "VITE_API_BASE_URL=${BACKEND_URL},VITE_APP_ENV=production"
```

**Force new revision (restart container):**
```bash
gcloud run services update email-assistant-web \
    --region us-west2 \
    --update-env-vars "VITE_API_BASE_URL=https://proto-api-47136482199.europe-west1.run.app,VITE_APP_ENV=production" \
    --no-traffic
```

**Then route traffic:**
```bash
gcloud run services update-traffic email-assistant-web \
    --region us-west2 \
    --to-latest
```

### Expected Behavior

When working correctly, you should see in browser console:
```
Config.js loaded: {VITE_API_BASE_URL: "https://proto-api-47136482199.europe-west1.run.app", VITE_APP_ENV: "production"}
Using runtime config from window.__APP_CONFIG__: {VITE_API_BASE_URL: "https://...", VITE_APP_ENV: "production"}
App Config: {API_BASE_URL: "https://...", APP_ENV: "production", ...}
```

And API calls should go to: `https://proto-api-47136482199.europe-west1.run.app/api/v1/...`






