# Email Assistant Frontend

React + TypeScript frontend for the Email Assistant application.

## Local Development

### Prerequisites

- Node.js 20+
- npm or yarn

### Setup

1. **Install dependencies:**
   ```bash
   npm install
   ```

2. **Create environment file:**
   ```bash
   cp .env.example .env.local
   ```

3. **Configure environment variables:**
   
   Edit `.env.local`:
   ```bash
   VITE_API_BASE_URL=http://localhost:8000
   VITE_APP_ENV=development
   ```

4. **Start development server:**
   ```bash
   npm run dev
   ```

   The app will be available at `http://localhost:5173` (or the port Vite assigns).

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `VITE_API_BASE_URL` | Backend API base URL (without `/api/v1`) | `http://localhost:8000` |
| `VITE_APP_ENV` | Application environment | `development` |

**Note**: Vite only exposes variables prefixed with `VITE_` to the client code.

## Building for Production

```bash
npm run build
```

The build output will be in the `dist/` directory.

## Testing Locally with Production Build

```bash
npm run build
npm run preview
```

## Deployment

See [DEPLOYMENT.md](./DEPLOYMENT.md) for Cloud Run deployment instructions.

## Project Structure

```
frontend/
├── src/
│   ├── components/     # React components
│   ├── services/       # API client and services
│   ├── config.ts       # Configuration (env vars)
│   └── main.tsx        # Entry point
├── public/             # Static assets
├── .env.example        # Environment variables template
├── Dockerfile          # Container image definition
└── nginx.conf          # Nginx configuration for production
```

## How Environment Variables Work

### Local Development
- Vite reads `.env.local` files automatically
- Variables are injected at build-time via `import.meta.env`
- Changes require restarting the dev server

### Cloud Run (Production)
- Environment variables are set at runtime via Cloud Run
- A startup script injects them into `config.js`
- No rebuild needed to change environment variables

The app checks runtime config first, then falls back to build-time config.
