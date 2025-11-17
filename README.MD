# Email Assistant — AI-Powered Google Sheets Helper

An intelligent assistant application that helps users interact with Google Sheets through natural language conversations. The application uses AI to understand user requests, generates Python code to manipulate Google Sheets, and executes the code automatically to complete tasks.

## 🚀 Features

- **💬 Natural Language Chat Interface**: Interact with Google Sheets using plain English
- **🤖 AI-Powered Code Generation**: Uses Google Vertex AI Gemini to generate Python code for sheet operations
- **📊 Google Sheets Integration**: Direct integration with Google Sheets API for reading and modifying spreadsheets
- **⚡ Automatic Code Execution**: Generated code is automatically executed to complete user requests
- **📱 Fully Responsive Design**: Beautiful, modern UI that works seamlessly on mobile, tablet, and desktop
- **🎨 Modern UI**: Built with React 19, TypeScript, Tailwind CSS v4.1, and daisyUI
- **✅ Honest Feedback**: Provides transparent feedback about task success or failure
- **🔄 Conversation Management**: Track and manage multiple conversations with full history
- **🧠 Companion Logging**: Understands natural, diary-style updates (workouts, medications, mood, etc.) and records them automatically in your sheet
- **🛡️ Admin Insights Console**: Captures every reasoning step, plan, and execution trail so admins can audit usage in real time

## 👤 Companion Mode

- Detects Google Sheet links mentioned anywhere in the conversation and remembers the active sheet for future updates
- Treats natural statements ("took my meds", "5 min workout", "feeling great except for a headache") as structured data to log
- Dynamically creates headers/columns (Date, Category, Notes, Metrics, Units, etc.) when the sheet lacks the right structure
- Politely asks clarifying questions whenever data, sheet selection, or measurement units are ambiguous
- Shares only the final outcome with end-users—internal planning and execution details are hidden for a calmer experience

## 🛡️ Admin Usage Tracking

- Every interaction records an audit log containing the LLM's JSON response, internal plan, code, and execution output
- A built-in Admin Console (frontend toggle) shows recent activity, per-step reasoning, sheet context, and execution traces
- Filter logs by conversation ID to monitor how the assistant evolves a specific user's sheet over time

## 🏗️ Architecture

### Backend (FastAPI)

- **Framework**: FastAPI with Python 3.9+
- **Database**: MongoDB (Firestore MongoDB API)
- **AI Engine**: Google Vertex AI Gemini
- **Code Execution**: Safe Python code execution with Google Sheets API integration
- **API**: RESTful API with comprehensive endpoints

### Frontend (React)

- **Framework**: React 19 with TypeScript
- **Styling**: Tailwind CSS v4.1 with daisyUI components
- **Icons**: lucide-react
- **Build Tool**: Vite 6.0
- **State Management**: React Hooks

## 📋 Prerequisites

### Backend

- Python 3.9+
- Virtual environment (recommended)
- MongoDB connection (Firestore MongoDB API)
- Google Cloud Project with Vertex AI enabled
- Google Service Account credentials with Sheets API access

### Frontend

- Node.js 18+ and npm

## 🛠️ Setup

### Backend Setup

1. **Create and activate a virtual environment:**

```bash
cd backend
python -m venv env

# Windows
env\Scripts\activate

# Linux/Mac
source env/bin/activate
```

2. **Install dependencies:**

```bash
pip install -r requirements.txt
```

3. **Configure environment variables:**

Create a `.env` file in the `backend/` directory (or root directory) with the following variables:

```env
# Required - Database
MONGODB_URL=mongodb://user:pass@...firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false
MONGODB_DB=helpy-database

# Required - Google Cloud / Vertex AI
GOOGLE_CLOUD_PROJECT=your-project-id
VERTEX_AI_LOCATION=us-central1

# Required - Google Service Account (set as environment variable)
GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\your\service-account-key.json
```

**Note**: The following variables are loaded from `.env`:

- `MONGODB_URL`
- `MONGODB_DB`
- `GOOGLE_CLOUD_PROJECT`
- `VERTEX_AI_LOCATION`

The `GOOGLE_APPLICATION_CREDENTIALS` should be set as an environment variable in your shell.

### Frontend Setup

1. **Navigate to frontend directory:**

```bash
cd frontend
```

2. **Install dependencies:**

```bash
npm install
```

3. **Configure API proxy:**

The frontend is configured to proxy API requests to `http://localhost:8000` (backend). This is set in `vite.config.ts`.

## 🚀 Running the Application

### Start Backend

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`

API Documentation (Swagger UI): `http://localhost:8000/docs`

### Start Frontend

```bash
cd frontend
npm run dev
```

The frontend will be available at `http://localhost:3000`

## ☁️ Deploying to Cloud Run

The backend API and frontend SPA can be deployed as two independent Cloud Run services.

### Prerequisites

- Google Cloud project with Cloud Run, Artifact Registry (or Container Registry), and Cloud Build APIs enabled
- `gcloud` CLI authenticated (`gcloud auth login`) and configured (`gcloud config set project <PROJECT_ID>`)
- Required environment variables and secrets available (MongoDB credentials, Google service account key, etc.)

### 1. Backend API Service (FastAPI)

```bash
# From the repository root
cd backend

# Build and push the container image
gcloud builds submit --tag gcr.io/PROJECT_ID/email-assistant-api

# Deploy to Cloud Run
gcloud run deploy email-assistant-api \
  --image gcr.io/PROJECT_ID/email-assistant-api \
  --region REGION \
  --allow-unauthenticated \
  --set-env-vars "MONGODB_URL=...",\
                 "MONGODB_DB=...",\
                 "GOOGLE_CLOUD_PROJECT=...",\
                 "VERTEX_AI_LOCATION=..." \
  --set-secrets "GOOGLE_APPLICATION_CREDENTIALS=projects/PROJECT_ID/secrets/SERVICE_ACCOUNT_JSON_KEY:latest"
```

**Notes**

- Replace `PROJECT_ID` and `REGION` with your values (e.g., `us-central1`).
- For production, store sensitive values in Secret Manager and reference them via `--set-secrets`.
- The service listens on port `8080` by default; Cloud Run sets the `PORT` environment variable automatically.

### 2. Frontend Web App (React SPA)

```bash
cd frontend

# Build and push the container image, injecting the backend API URL
gcloud builds submit \
  --config cloudbuild.yaml \
  --substitutions _VITE_API_BASE_URL=https://email-assistant-api-xyz.a.run.app

# Deploy to Cloud Run
gcloud run deploy email-assistant-web \
  --image gcr.io/PROJECT_ID/email-assistant-web \
  --region REGION \
  --allow-unauthenticated
```

**Notes**

- Replace `https://email-assistant-api-xyz.a.run.app` with the URL returned after deploying the backend service.
- The `VITE_API_BASE_URL` substitution is embedded in the static build; rebuild and redeploy the frontend if the backend URL changes.
- Alternatively, you can build locally: `docker build -t gcr.io/PROJECT_ID/email-assistant-web --build-arg VITE_API_BASE_URL=... .`

### 3. Post-Deployment

- Confirm both services are running: `gcloud run services list --region REGION`
- (Optional) Enable Cloud Run Domain Mapping to use custom domains.
- Configure IAM and Access Control to restrict who can invoke the backend if required.
- Monitor logs via `gcloud logs read --project PROJECT_ID --region REGION --service email-assistant-api` (or `email-assistant-web`).

## 📁 Project Structure

```
email-assistant/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/          # API route handlers
│   │   │       ├── chat.py      # Chat endpoints
│   │   │       ├── conversations.py
│   │   │       ├── messages.py
│   │   │       ├── actions.py
│   │   │       ├── admin.py
│   │   │       └── ai.py
│   │   ├── core/
│   │   │   ├── config.py        # Configuration & settings
│   │   │   └── database.py      # Database connection
│   │   ├── services/
│   │   │   ├── chat_engine.py   # Chat orchestration
│   │   │   ├── llm_engine.py     # Vertex AI integration
│   │   │   ├── code_executor.py # Code execution
│   │   │   ├── sheet_processor.py # Google Sheets API
│   │   │   └── transport.py     # Email/SMS transport
│   │   └── main.py              # FastAPI app entry point
│   ├── requirements.txt
│   └── .env                      # Environment variables
│
├── frontend/
│   ├── src/
│   │   ├── components/          # React components
│   │   │   ├── ChatInterface.tsx
│   │   │   ├── ConversationList.tsx
│   │   │   ├── MessageBubble.tsx
│   │   │   └── CodePreview.tsx
│   │   ├── services/
│   │   │   └── api.ts           # API client
│   │   ├── App.tsx              # Main app component
│   │   ├── main.tsx             # Entry point
│   │   └── index.css            # Global styles
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   └── tsconfig.json
│
├── specifications/               # Architecture & API docs
├── README.MD                    # This file
└── PROJECT_STATUS.md            # Project status tracking
```

## 🔌 API Endpoints

### Chat Endpoints

- **`POST /api/v1/chat/start`** - Start a new chat conversation

  - Returns: `{ "conversation_id": "chat_..." }`

- **`POST /api/v1/chat/{conversation_id}`** - Send a message

  - Body:
    ```json
    {
      "message": "Add columns: first name, last name, email",
      "google_sheets_url": "https://docs.google.com/spreadsheets/d/..."
    }
    ```
  - Returns: Chat response with code preview and execution results

- **`GET /api/v1/chat/list`** - List all conversations

- **`GET /api/v1/chat/{conversation_id}/history`** - Get conversation history

### Other Endpoints

- **Conversations**: `/api/v1/conversations`
- **Messages**: `/api/v1/messages`
- **Actions**: `/api/v1/actions`
- **Admin**: `/api/v1/admin`
- **AI**: `/api/v1/ai`

See `specifications/API_REFERENCE.md` for complete API documentation.

## 💡 Usage Examples

### Using the Web Interface

1. **Start the application** (backend and frontend)
2. **Open** `http://localhost:3000` in your browser
3. **Click "New Chat"** to start a conversation
4. **Optionally provide a Google Sheets URL** in the input field
5. **Type your request** in natural language, e.g.:
   - "What columns are in this sheet?"
   - "Add columns: first name, last name, email, phone"
   - "Add 5 rows of mock data"
   - "Update cell A1 to 100"
6. **View the response** - The AI will generate code and execute it automatically

### Using the API Directly

```bash
# Start a conversation
curl -X POST "http://localhost:8000/api/v1/chat/start"

# Send a message
curl -X POST "http://localhost:8000/api/v1/chat/chat_abc123" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What columns are in this sheet?",
    "google_sheets_url": "https://docs.google.com/spreadsheets/d/..."
  }'
```

## 🔐 Environment Variables

### Required Variables

| Variable                         | Description                  | Example                                         |
| -------------------------------- | ---------------------------- | ----------------------------------------------- |
| `MONGODB_URL`                    | MongoDB connection string    | `mongodb://user:pass@...firestore.goog:443/...` |
| `MONGODB_DB`                     | Database name                | `helpy-database`                                |
| `GOOGLE_CLOUD_PROJECT`           | Google Cloud project ID      | `my-project-id`                                 |
| `VERTEX_AI_LOCATION`             | Vertex AI region             | `us-central1`                                   |
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to service account JSON | `C:\\path\\to\\key.json` |
| `VITE_API_BASE_URL`              | Frontend API base URL (set at build time) | `https://email-assistant-api-xyz.a.run.app` |

### Setting Environment Variables

**PowerShell:**

```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS="C:\path\to\key.json"
$env:GOOGLE_CLOUD_PROJECT="your-project-id"
$env:VERTEX_AI_LOCATION="us-central1"
```

**Command Prompt:**

```cmd
set "GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\key.json"
set "GOOGLE_CLOUD_PROJECT=your-project-id"
set "VERTEX_AI_LOCATION=us-central1"
```

**Git Bash / Linux / Mac:**

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/key.json"
export GOOGLE_CLOUD_PROJECT="your-project-id"
export VERTEX_AI_LOCATION="us-central1"

# Frontend build environment
export VITE_API_BASE_URL="https://email-assistant-api-xyz.a.run.app"
```

## 🎨 Frontend Features

- **Responsive Design**: Fully responsive layout that adapts to all screen sizes
- **Mobile Support**: Slide-out sidebar drawer for mobile devices
- **Modern UI**: Beautiful gradient backgrounds, smooth animations, and intuitive interactions
- **Real-time Updates**: Instant message updates and conversation synchronization
- **Execution Summaries**: Clear, honest feedback on actions taken
- **Error Handling**: Transparent messaging when tasks fail and why

## 🔧 Development

### Backend Development

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### Frontend Development

```bash
cd frontend
npm run dev
```

### Building for Production

**Frontend:**

```bash
cd frontend
npm run build
```

The production build will be in `frontend/dist/`

## 🐛 Troubleshooting

### Backend Issues

- **Pydantic `BaseSettings` error**: Ensure `pydantic-settings` is installed
- **MongoDB connection error**: Verify `MONGODB_URL` is correct and accessible
- **Google API errors**: Check that `GOOGLE_APPLICATION_CREDENTIALS` is set correctly
- **Vertex AI errors**: Verify `GOOGLE_CLOUD_PROJECT` and `VERTEX_AI_LOCATION` are correct

### Frontend Issues

- **API connection errors**: Ensure backend is running on `http://localhost:8000`
- **Build errors**: Run `npm install` to ensure all dependencies are installed
- **TypeScript errors**: Check that all types are properly defined

## 📚 Documentation

- **API Reference**: `specifications/API_REFERENCE.md`
- **Architecture**: `specifications/ARCHITECTURE.md`
- **Database Schema**: `specifications/DATABASE_SCHEMA.md`
- **Project Status**: `PROJECT_STATUS.md`

## 🛡️ Security Notes

- **Never commit** service account JSON files or `.env` files to version control
- **Use environment variables** for sensitive credentials
- **Restrict API access** in production environments
- **Use secret managers** (e.g., Google Secret Manager) for production deployments

## 📝 License

This project is private and proprietary.

## 🤝 Contributing

This is a private project. For questions or issues, please contact the project maintainers.

---

**Built with ❤️ using FastAPI, React, and Google Vertex AI**
