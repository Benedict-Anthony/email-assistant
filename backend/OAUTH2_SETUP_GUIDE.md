# OAuth2 Setup Guide - Fixing "Access Denied" Error

## Error: "Helpy has not completed the Google verification process"

This error occurs because your OAuth2 app is in **testing mode** and your email address is not added as a test user.

## Solution: Add Test Users

### Step 1: Go to OAuth Consent Screen

1. Open [Google Cloud Console](https://console.cloud.google.com/)
2. Select your project
3. Go to **APIs & Services** > **OAuth consent screen**

### Step 2: Add Test Users

1. Scroll down to the **Test users** section
2. Click **+ ADD USERS**
3. Add your email address: `benwebdev29@gmail.com`
4. Click **ADD**
5. You can add multiple test users if needed

### Step 3: Save and Try Again

1. Make sure you've saved the changes
2. Try connecting your Google account again from the app
3. It should work now!

## Understanding OAuth Consent Screen Modes

### Testing Mode (Current)
- ✅ Quick setup, no verification needed
- ✅ Works for development and testing
- ❌ Only works for test users you add
- ❌ Limited to 100 test users
- ❌ Shows "unverified app" warning

### Production Mode
- ✅ Works for any Google user
- ✅ No user limit
- ✅ No "unverified app" warning
- ❌ Requires Google verification process
- ❌ Takes several days/weeks
- ❌ Requires privacy policy, terms of service, etc.

## For Development: Use Testing Mode

For now, **testing mode is perfect** for development. Just add your email (and any other testers) as test users.

## Quick Checklist

- [ ] OAuth consent screen is configured
- [ ] App is in "Testing" mode
- [ ] Your email is added as a test user
- [ ] Redirect URI is added: `http://localhost:8000/api/v1/oauth2/callback`
- [ ] OAuth2 credentials (Client ID & Secret) are set in `.env`
- [ ] Server is restarted after changes

## If You Still Get Errors

1. **Double-check the test user email** - Must match exactly (case-sensitive)
2. **Wait a few minutes** - Changes can take a moment to propagate
3. **Clear browser cache** - Sometimes cached OAuth errors persist
4. **Check the redirect URI** - Must match exactly in Google Console
5. **Verify Client ID** - Make sure you're using the correct OAuth2 Client ID

## Moving to Production (Later)

When you're ready to make the app public:

1. Complete the OAuth consent screen verification
2. Submit for Google verification
3. Wait for approval (can take days/weeks)
4. Switch to "Production" mode

For now, testing mode with test users is the way to go!


