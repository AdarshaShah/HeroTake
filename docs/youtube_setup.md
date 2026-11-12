# YouTube Setup & Analytics Guide

HeroTake offers two modes for YouTube integration:

---

## Mode 1: Zero-Config Offline Mode (Default & Privacy-First)

**No API keys, no Google Cloud accounts, and zero cloud setup required.**

1. Go to **YouTube Studio** (`studio.youtube.com`).
2. Navigate to **Analytics > Content > Shorts**.
3. Click **Advanced Mode** (top right) > **Export current view > Comma-separated values (.csv)**.
4. Drop the exported `Table data.csv` into your project directory or pass it to `/herotake-director`.
5. The `herotake-analytics-agent` crunches viewer drop-off points, calculates APV retention cliffs, and outputs `retention_calibration.json` completely offline.

---

## Mode 2: Automated Live Sync via Google Cloud (Optional Power Feature)

For creators who want automated fetching of private retention curves and direct draft uploads:

### Step 1: Create Google Cloud Project
1. Visit the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project named `HeroTake Studio`.
3. Under **APIs & Services > Library**, enable:
   - **YouTube Data API v3**
   - **YouTube Analytics API**

### Step 2: Configure OAuth Consent Screen
1. Go to **APIs & Services > OAuth consent screen**.
2. Select **External** and fill in your app name and email.
3. Add the scopes:
   - `https://www.googleapis.com/auth/youtube.readonly`
   - `https://www.googleapis.com/auth/yt-analytics.readonly`
4. Under **Test Users**, add your personal Google account email.

### Step 3: Download Credentials
1. Go to **APIs & Services > Credentials > Create Credentials > OAuth client ID**.
2. Choose **Desktop App**.
3. Download the JSON file and save it as `client_secret.json` in your local project root.
4. *(Note: `client_secret.json` is protected by `.gitignore` and will never be committed to Git).*

### Step 4: Authorize
Run the interactive authorization script:
```bash
python integrations/youtube/fetch_channel_metadata.py --login
```
A browser window will open. Click "Allow" to generate your local `youtube_token.json`.
