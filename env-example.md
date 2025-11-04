# Environment Example (Local Development)

# Note: This file is optional. The app does NOT auto-load it.

# Set variables in your shell or use a dotenv runner when launching.

# Core App

APP_ENV=development
WEBHOOK_SECRET=dev-secret

# Firestore Mongo API (replace with your URL and DB name)

MONGODB_URL=mongodb://<user>:<pass>@<project-id>.nam5.firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false
MONGODB_DB=helpy-database

# Google Credentials (used later for Sheets/Drive SDKs)

# Absolute Windows path example:

GOOGLE_APPLICATION_CREDENTIALS=C:\\Users\\bened\\Desktop\\LocalGithub\\Idar\\email-assistant\\helpy-proto-1-e684418306a0.json

# Email/SMS Providers (testing via dry-run endpoints)

# Email providers: sendgrid | ses | mock

EMAIL_PROVIDER=sendgrid

# SMS providers: sns | mock

SMS_PROVIDER=sns

# SendGrid (email)

SENDGRID_API_KEY=YOUR_SENDGRID_API_KEY
SENDER_EMAIL=bot@assistant.com

# AWS (SNS/SES)

AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=YOUR_AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY=YOUR_AWS_SECRET_ACCESS_KEY

# LLM (optional for later stages)

OPENAI_API_KEY=YOUR_OPENAI_API_KEY

# Vertex AI (Gemini via Google — recommended)

# Project and region for Vertex AI

GOOGLE_CLOUD_PROJECT=your-gcp-project-id
VERTEX_AI_LOCATION=us-central1

# Default Gemini models (can be changed later)

GEMINI_FAST_MODEL=gemini-1.5-flash
GEMINI_REASONING_MODEL=gemini-1.5-pro

#############################

# Notes about Google service account JSON

#############################

# With GOOGLE_APPLICATION_CREDENTIALS set to a service account JSON, you CAN:

# - Call server-side Google Cloud APIs where the service account has IAM roles

# (e.g., Vertex AI, Secret Manager, Cloud Logging, GCS) once APIs are enabled.

# - Access Google Drive/Sheets DOCS ONLY if the files are shared with the

# service account or via Workspace domain-wide delegation (DWD).

#

# You CANNOT (with the JSON alone):

# - Access end-user Gmail mailboxes or send-as; requires OAuth user consent

# or Workspace DWD + scopes (not available for consumer Gmail accounts).

# - Access Drive/Docs/Sheets you don't own or that are not shared to the

# service account (or without DWD impersonation).

# - Use Maps Platform (requires API key), YouTube/Ads APIs (require OAuth/

# partner setup), or Firebase client flows (need client credentials).

# - Authenticate to Firestore MongoDB API: the MONGODB_URL uses SCRAM

# username/password; the service account JSON is not used for that connection.

#############################

# Remove env files and unset variables (cleanup)

#############################

# Delete local env files (if created):

# PowerShell/CMD: del .env .env.local 2> NUL

# Git Bash: rm -f .env .env.local

# Unset variables in current session:

# PowerShell: Remove-Item Env:\GOOGLE_APPLICATION_CREDENTIALS

# CMD: set GOOGLE_APPLICATION_CREDENTIALS=

# Git Bash: unset GOOGLE_APPLICATION_CREDENTIALS
