# Settings Class Refactor - Cloud Run Environment Variables Priority

## Problem

OAuth2 environment variables set in Cloud Run were not being read correctly, causing:

```
"OAuth2 is not configured. Please set GOOGLE_OAUTH2_CLIENT_ID and GOOGLE_OAUTH2_CLIENT_SECRET"
```

Even though the variables were correctly set in Cloud Run service configuration.

## Solution

Refactored `app/core/config.py` to ensure **Cloud Run environment variables always take priority** over `.env` file values.

## Key Changes

### 1. **Priority Order (Highest to Lowest)**

1. **`os.environ`** (Cloud Run / System environment variables) - **HIGHEST PRIORITY**
2. **`.env` file** (local development fallback) - Only loaded if variable doesn't exist in `os.environ`
3. **Field defaults** - Used only if neither above sources provide the value

### 2. **Manual .env Loading Strategy**

```python
def _load_env_file_for_missing_vars():
    """Load .env file only for environment variables that don't exist in os.environ."""
    from dotenv import dotenv_values

    env_paths = [
        Path(__file__).parent.parent / ".env",  # backend/.env
        Path(__file__).parent.parent.parent / ".env",  # root/.env
    ]

    for env_path in env_paths:
        if env_path.exists():
            env_values = dotenv_values(env_path)
            # ONLY set variables that don't already exist in os.environ
            for key, value in env_values.items():
                if key and value and key not in os.environ:
                    os.environ[key] = value
            break
```

This ensures:

- ✅ Cloud Run env vars are NEVER overwritten by .env file
- ✅ .env file is used as fallback for local development
- ✅ No conflicts between production and local environments

### 3. **Dual Model Validators**

#### Before Field Validation (`mode="before"`)

```python
@model_validator(mode="before")
@classmethod
def ensure_os_environ_priority(cls, data: dict) -> dict:
    """Explicitly read from os.environ first."""
    # Reads directly from os.environ and populates data dict
    # This runs BEFORE Pydantic's field validation
```

#### After Field Validation (`mode="after"`)

```python
@model_validator(mode="after")
def final_env_check(self):
    """Final safety check - reads from os.environ if values are still empty."""
    # Ultimate fallback guarantee
    # Ensures Cloud Run env vars are NEVER missed
```

### 4. **Proper Pydantic Configuration**

```python
model_config = SettingsConfigDict(
    env_file=None,  # We handle .env manually
    case_sensitive=False,  # Case-insensitive matching
    env_ignore_empty=False,  # Don't ignore empty values
    # BaseSettings automatically converts:
    # google_oauth2_client_id -> GOOGLE_OAUTH2_CLIENT_ID
)
```

## How It Works

### In Cloud Run (Production)

1. Cloud Run sets environment variables in `os.environ` at container startup
2. `_load_env_file_for_missing_vars()` runs - checks `.env` but finds variables already in `os.environ`, so doesn't override them
3. `ensure_os_environ_priority()` validator runs BEFORE field validation - reads directly from `os.environ` and populates the data dict
4. Pydantic validates fields using values from `os.environ`
5. `final_env_check()` validator runs AFTER validation - double-checks by reading from `os.environ` again if values are empty

**Result**: Cloud Run environment variables are always used ✅

### In Local Development

1. `os.environ` is checked first - if variables aren't set (normal for local dev)
2. `_load_env_file_for_missing_vars()` finds `.env` file and loads missing variables into `os.environ`
3. Validators read from `os.environ` (which now contains values from `.env`)
4. Settings are loaded successfully

**Result**: `.env` file works as fallback for local development ✅

## Environment Variables Supported

| Field Name                    | Environment Variable          | Priority                   |
| ----------------------------- | ----------------------------- | -------------------------- |
| `mongodb_url`                 | `MONGODB_URL`                 | Cloud Run > .env > default |
| `mongodb_db`                  | `MONGODB_DB`                  | Cloud Run > .env > default |
| `google_cloud_project`        | `GOOGLE_CLOUD_PROJECT`        | Cloud Run > .env > default |
| `vertex_ai_location`          | `VERTEX_AI_LOCATION`          | Cloud Run > .env > default |
| `google_oauth2_client_id`     | `GOOGLE_OAUTH2_CLIENT_ID`     | Cloud Run > .env > default |
| `google_oauth2_client_secret` | `GOOGLE_OAUTH2_CLIENT_SECRET` | Cloud Run > .env > default |
| `google_oauth2_redirect_uri`  | `GOOGLE_OAUTH2_REDIRECT_URI`  | Cloud Run > .env > default |

## Testing

### Verify in Cloud Run

1. **Check environment variables are set**:

   ```bash
   gcloud run services describe proto-api \
       --region us-west2 \
       --format="json(spec.template.spec.containers[0].env)"
   ```

2. **Test OAuth2 config endpoint**:

   ```bash
   curl https://your-api-url.run.app/api/v1/oauth2/config-check
   ```

3. **Check logs**:
   ```bash
   gcloud run services logs read proto-api --region us-west2 --limit 50
   ```

### Verify Locally

1. **Create `.env` file** in `backend/` directory:

   ```bash
   GOOGLE_OAUTH2_CLIENT_ID=your-client-id
   GOOGLE_OAUTH2_CLIENT_SECRET=your-client-secret
   GOOGLE_OAUTH2_REDIRECT_URI=http://localhost:8000/api/v1/oauth2/callback
   ```

2. **Test settings loading**:
   ```python
   from app.core.config import settings
   print(f"Client ID: {settings.google_oauth2_client_id}")
   print(f"Client Secret: {'SET' if settings.google_oauth2_client_secret else 'NOT SET'}")
   ```

## Benefits

✅ **Cloud Run Priority**: Environment variables from Cloud Run always take precedence  
✅ **Local Dev Support**: `.env` file works as fallback for local development  
✅ **Production Ready**: Multiple safety checks ensure env vars are never missed  
✅ **Backward Compatible**: Existing code using `settings.google_oauth2_client_id` continues to work  
✅ **Clear Priority**: Explicit order makes behavior predictable and debuggable

## Deployment

After this refactor:

1. **Rebuild and redeploy**:

   ```bash
   cd backend
   gcloud builds submit --config=cloudbuild.yaml \
       --substitutions=_MONGODB_URL="your_mongodb_url",_MONGODB_DB="helpy-database"
   ```

2. **Verify OAuth2 works**:
   ```bash
   curl https://your-api-url.run.app/api/v1/oauth2/authorize
   ```

The "OAuth2 is not configured" error should now be resolved! 🎉
