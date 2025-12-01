# Frontend Environment Variables Configuration

The frontend supports loading the API base URL and other configuration from environment variables via multiple methods.

## Supported Methods (Priority Order)

1. **Cloud Run Environment Variables** (Highest Priority)
   - Set via `--set-env-vars` when deploying
   - Used in production deployments

2. **.env File** (Medium Priority)
   - For local Docker runs
   - Loaded by `inject-runtime-config.sh` at container startup

3. **Build-time Variables** (Lowest Priority)
   - Set during `docker build` via `--build-arg`
   - Used as fallback values

4. **Default Values**
   - Fallback if nothing else is set

## Configuration Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `VITE_API_BASE_URL` | Backend API base URL (without `/api/v1`) | `http://localhost:8000` | Yes (for production) |
| `VITE_APP_ENV` | Application environment | `production` | No |

## Usage Examples

### 1. Local Development with Vite (Development Server)

Create a `.env.local` file in the `frontend/` directory:

```bash
# .env.local
VITE_API_BASE_URL=http://localhost:8000
VITE_APP_ENV=development
```

Vite automatically loads `.env.local` files. Start the dev server:

```bash
npm run dev
```

### 2. Local Docker Build with .env File

Create a `.env` file in the `frontend/` directory:

```bash
# .env
VITE_API_BASE_URL=http://localhost:8000
VITE_APP_ENV=development
```

Build and run:

```bash
# Option A: Copy .env into image (if you want it baked in)
docker build -t frontend-image .

# Option B: Mount .env as volume (recommended for local dev)
docker build -t frontend-image .
docker run -p 8080:8080 \
  -v $(pwd)/.env:/app/.env \
  frontend-image
```

### 3. Docker Build with Build Arguments

```bash
docker build \
  --build-arg VITE_API_BASE_URL=http://localhost:8000 \
  --build-arg VITE_APP_ENV=development \
  -t frontend-image .
```

### 4. Cloud Run Deployment (Recommended for Production)

Deploy using Cloud Build with substitution variables:

```bash
cd frontend

# Get backend URL first
BACKEND_URL=$(gcloud run services describe email-assistant-api \
  --region us-west2 \
  --format 'value(status.url)')

# Deploy with environment variables
gcloud builds submit \
  --config=cloudbuild.yaml \
  --substitutions=_VITE_API_BASE_URL="${BACKEND_URL}"
```

Or update environment variables on existing service:

```bash
gcloud run services update email-assistant-web \
  --region us-west2 \
  --update-env-vars "VITE_API_BASE_URL=https://your-backend.run.app,VITE_APP_ENV=production"
```

### 5. Local Docker Run with Environment Variables

```bash
docker run -p 8080:8080 \
  -e VITE_API_BASE_URL=http://localhost:8000 \
  -e VITE_APP_ENV=development \
  frontend-image
```

## How It Works

### For Local Development (Vite Dev Server)

Vite automatically loads environment variables from:
- `.env.local` (loaded in all environments, ignored by git)
- `.env.development` (loaded in development)
- `.env` (loaded in all environments)
- Variables are accessible via `import.meta.env.VITE_*`

### For Docker/Production (Built Static Files)

1. **At Container Startup**: `inject-runtime-config.sh` runs
   - Loads `/app/.env` file if it exists
   - Reads environment variables (Cloud Run or Docker `-e` flags)
   - Creates `/usr/share/nginx/html/config.js` with `window.__APP_CONFIG__`

2. **In Browser**: `config.ts` loads configuration
   - First checks `window.__APP_CONFIG__` (runtime config)
   - Falls back to build-time values if runtime config is empty
   - Uses defaults if nothing is set

## File Structure

```
frontend/
├── .env                    # For local Docker runs (gitignored)
├── .env.local             # For Vite dev server (gitignored)
├── .env.example           # Template (committed to git)
├── inject-runtime-config.sh  # Runtime config injector
├── src/
│   └── config.ts          # Config loader
└── Dockerfile             # Docker configuration
```

## Creating .env File

Create a `.env` file in the `frontend/` directory:

```bash
# Frontend Environment Variables
VITE_API_BASE_URL=http://localhost:8000
VITE_APP_ENV=development
```

**Important Notes:**
- For local development with Vite: Use `.env.local` (automatically gitignored)
- For Docker builds: Use `.env` and mount as volume or copy into image
- For Cloud Run: Use `--set-env-vars` (no .env file needed)
- Never commit `.env` files with secrets to git
- Always use `.env.example` as a template

## Verification

After deployment, check the browser console:

```javascript
// Should show your configuration
console.log(window.__APP_CONFIG__);
console.log(import.meta.env.VITE_API_BASE_URL);
```

Or check container logs:

```bash
# For Docker
docker logs <container-id>

# For Cloud Run
gcloud run services logs read email-assistant-web --region us-west2
```

You should see:
```
Loading environment variables from /app/.env...
  ✓ Loaded from .env: VITE_API_BASE_URL
Runtime config injected successfully:
  VITE_API_BASE_URL: http://localhost:8000
```

## Troubleshooting

### Environment variables not loading?

1. **Check file location**: `.env` should be in `frontend/` directory
2. **Check syntax**: Use `KEY=value` format (no spaces around `=`)
3. **Check variable names**: Must start with `VITE_` for Vite to load them
4. **Check runtime logs**: Look at container startup logs
5. **Check browser console**: Verify `window.__APP_CONFIG__` exists

### Build-time vs Runtime

- **Build-time** (`import.meta.env`): Set during `npm run build`, baked into static files
- **Runtime** (`window.__APP_CONFIG__`): Set at container startup, loaded by script

For production, prefer runtime configuration for flexibility.

