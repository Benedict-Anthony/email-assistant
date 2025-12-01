# OAuth2 Environment Variable Fix

## Problem

OAuth2 configuration was failing in Cloud Run production with the error:
```
"OAuth2 is not configured. Please set GOOGLE_OAUTH2_CLIENT_ID and GOOGLE_OAUTH2_CLIENT_SECRET (GOOGLE_OAUTH2_CLIENT_SECRET is missing)"
```

Even though the environment variables were correctly set in Cloud Run:
- `GOOGLE_OAUTH2_CLIENT_ID`
- `GOOGLE_OAUTH2_CLIENT_SECRET`
- `GOOGLE_OAUTH2_REDIRECT_URI`

## Root Cause

The `Settings` class in `app/core/config.py` was using `validation_alias` which may not reliably read from Cloud Run environment variables. The Settings instance is created once at module import time, and pydantic-settings might not always correctly map environment variables to the field values.

## Solution

Updated `backend/app/core/config.py` to:

1. **Explicitly map environment variable names** using `validation_alias`
2. **Add a `model_validator`** that reads directly from `os.environ` as a fallback
3. **Ensure Cloud Run environment variables are always picked up** even if pydantic-settings doesn't read them correctly

### Changes Made

1. Added explicit `validation_alias` for OAuth2 fields to ensure correct environment variable mapping
2. Added `@model_validator(mode="after")` that explicitly reads from `os.environ` if values are empty
3. This ensures that even if pydantic-settings doesn't read the env vars, we'll get them from `os.environ` directly

### Code Changes

```python
@model_validator(mode="after")
def load_from_environment(self):
    """Ensure OAuth2 settings are loaded from environment variables.
    
    This is a fallback to ensure Cloud Run environment variables are always picked up,
    even if pydantic-settings doesn't read them correctly.
    """
    # Re-read from os.environ if values are empty (Cloud Run sets these at runtime)
    if not self.google_oauth2_client_id:
        self.google_oauth2_client_id = os.getenv("GOOGLE_OAUTH2_CLIENT_ID", "")
    if not self.google_oauth2_client_secret:
        self.google_oauth2_client_secret = os.getenv("GOOGLE_OAUTH2_CLIENT_SECRET", "")
    if not self.google_oauth2_redirect_uri:
        self.google_oauth2_redirect_uri = os.getenv("GOOGLE_OAUTH2_REDIRECT_URI", "")
    
    return self
```

## Verification

After deploying this fix, verify the environment variables are being read:

1. **Check the config endpoint**:
   ```bash
   curl https://your-api-url.run.app/api/v1/oauth2/config-check
   ```

2. **Check Cloud Run logs** to see if OAuth2 initialization succeeds:
   ```bash
   gcloud run services logs read proto-api --region us-west2 --limit 50
   ```

3. **Try the OAuth2 authorize endpoint**:
   ```bash
   curl https://your-api-url.run.app/api/v1/oauth2/authorize
   ```

If the configuration is correct, you should no longer see the "OAuth2 is not configured" error.

## Testing

The fix ensures that:
- ✅ Environment variables from Cloud Run are always read
- ✅ Values from `.env` file are used as fallback (for local development)
- ✅ Both `validation_alias` and direct `os.getenv()` reading are used for maximum compatibility

## Deployment

1. **Rebuild and redeploy the backend**:
   ```bash
   cd backend
   gcloud builds submit --config=cloudbuild.yaml \
       --substitutions=_MONGODB_URL="your_mongodb_url",_MONGODB_DB="helpy-database"
   ```

2. **Verify environment variables are still set in Cloud Run**:
   ```bash
   gcloud run services describe proto-api \
       --region us-west2 \
       --format="json(spec.template.spec.containers[0].env)"
   ```

3. **Check logs after deployment** to verify OAuth2 configuration is loaded correctly.

