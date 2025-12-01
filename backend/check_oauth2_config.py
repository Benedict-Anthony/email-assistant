#!/usr/bin/env python3
"""Script to check OAuth2 configuration"""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Load environment variables
from dotenv import load_dotenv

env_paths = [
    Path(__file__).parent / ".env",
    Path(__file__).parent.parent / ".env",
]

for env_path in env_paths:
    if env_path.exists():
        print(f"Loading .env from: {env_path}")
        load_dotenv(env_path, override=True)
        break
else:
    print("Warning: No .env file found")

# Check environment variables
print("\n=== OAuth2 Configuration Check ===\n")

client_id = os.getenv("GOOGLE_OAUTH2_CLIENT_ID")
client_secret = os.getenv("GOOGLE_OAUTH2_CLIENT_SECRET")
redirect_uri = os.getenv("GOOGLE_OAUTH2_REDIRECT_URI")

print(f"GOOGLE_OAUTH2_CLIENT_ID: {'✓ Set' if client_id else '✗ Missing'}")
if client_id:
    print(f"  Value: {client_id[:20]}..." if len(client_id) > 20 else f"  Value: {client_id}")

print(f"\nGOOGLE_OAUTH2_CLIENT_SECRET: {'✓ Set' if client_secret else '✗ Missing'}")
if client_secret:
    print(f"  Value: {'*' * min(20, len(client_secret))}...")

print(f"\nGOOGLE_OAUTH2_REDIRECT_URI: {'✓ Set' if redirect_uri else '✗ Missing (will use default)'}")
if redirect_uri:
    print(f"  Value: {redirect_uri}")

# Try to load from Settings
print("\n=== Settings Class Check ===\n")
try:
    from app.core.config import settings

    print(f"settings.google_oauth2_client_id: {'✓ Set' if settings.google_oauth2_client_id else '✗ Missing'}")
    if settings.google_oauth2_client_id:
        print(f"  Value: {settings.google_oauth2_client_id[:20]}...")

    print(f"\nsettings.google_oauth2_client_secret: {'✓ Set' if settings.google_oauth2_client_secret else '✗ Missing'}")
    if settings.google_oauth2_client_secret:
        print(f"  Value: {'*' * min(20, len(settings.google_oauth2_client_secret))}...")

    print(f"\nsettings.google_oauth2_redirect_uri: {'✓ Set' if settings.google_oauth2_redirect_uri else '✗ Missing'}")
    if settings.google_oauth2_redirect_uri:
        print(f"  Value: {settings.google_oauth2_redirect_uri}")

    # Try to initialize OAuth2Service
    print("\n=== OAuth2Service Initialization Check ===\n")
    try:
        from app.services.oauth2_service import OAuth2Service

        service = OAuth2Service()
        print("✓ OAuth2Service initialized successfully!")
        print(f"  Client ID: {service.client_id[:20]}...")
        print(f"  Redirect URI: {service.redirect_uri}")
    except RuntimeError as e:
        print(f"✗ OAuth2Service initialization failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

except Exception as e:
    print(f"✗ Error loading settings: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n✓ All checks passed! OAuth2 is properly configured.\n")





