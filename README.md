# YTScheduler

A Django web application for uploading and scheduling YouTube videos across multiple channels using the YouTube Data API v3.

---

## Architecture Overview

```
ytscheduler/
├── ytscheduler/          # Django project (settings, root URLs, auth views)
│   ├── settings.py
│   ├── urls.py
│   ├── auth_urls.py
│   ├── auth_views.py     # Google OAuth flow
│   └── wsgi.py
├── channels/             # YouTube channel management app
│   ├── models.py         # YouTubeChannel model (stores OAuth tokens)
│   ├── views.py
│   └── urls.py
├── videos/               # Video upload & scheduling app
│   ├── models.py         # Video + UploadLog models
│   ├── views.py
│   ├── forms.py
│   ├── youtube_service.py  # Core YouTube API upload logic
│   └── urls.py
├── templates/            # All HTML templates
├── static/               # CSS + JS
├── media/                # Uploaded video/thumbnail files (local)
├── requirements.txt
├── .env.example
└── client_secrets.json.example
```

### How scheduling works (no Celery/Redis needed)

1. User fills the upload form with a future publish datetime.
2. The app uploads the video **immediately** to YouTube as **private**.
3. The YouTube API accepts `publishAt` in the video's `status`, which tells YouTube to auto-publish at that time.
4. Once uploaded, the server is done. YouTube handles publishing automatically.
5. No worker processes, no cron jobs, no server needs to stay on.

---

## Step 1 — Local Setup

### 1.1 Clone and create virtual environment

```bash
git clone <your-repo> ytscheduler
cd ytscheduler
python3 -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 1.2 Configure environment

```bash
cp .env.example .env
# Edit .env — set SECRET_KEY at minimum
```

Generate a secret key:
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

---

## Step 2 — Google Cloud Console Setup

### 2.1 Create a project

1. Go to https://console.cloud.google.com/
2. Click **New Project** → give it a name → Create.

### 2.2 Enable the YouTube Data API v3

1. In the left menu: **APIs & Services → Library**
2. Search for **YouTube Data API v3**
3. Click **Enable**

### 2.3 Configure OAuth consent screen

1. **APIs & Services → OAuth consent screen**
2. Choose **External** (for personal use) → Create
3. Fill in:
   - App name: `YTScheduler`
   - User support email: your email
   - Developer contact email: your email
4. Click **Save and Continue** through Scopes (skip for now)
5. On **Test users**, add your Google account email(s)
6. Click **Save and Continue** → **Back to Dashboard**

> ⚠️ While the app is in "Testing" mode, only test users can connect. This is fine for personal use. To go live, publish the app (requires Google review).

### 2.4 Create OAuth 2.0 credentials

1. **APIs & Services → Credentials → Create Credentials → OAuth client ID**
2. Application type: **Web application**
3. Name: `YTScheduler Local`
4. **Authorized redirect URIs**: Add `http://localhost:8000/auth/callback/`
5. Click **Create**
6. Download the JSON file

### 2.5 Save credentials

```bash
# Rename the downloaded file:
mv ~/Downloads/client_secret_*.json client_secrets.json
# Place it in the project root (same folder as manage.py)
```

---

## Step 3 — Database Setup

```bash
python manage.py makemigrations videos
python manage.py makemigrations channels
python manage.py migrate
python manage.py createsuperuser
# Enter username, email (optional), password
```

---

## Step 4 — Run the Development Server

```bash
python manage.py runserver
```

Open http://localhost:8000 in your browser.

1. Log in with the superuser credentials you created.
2. Go to **Channels → Connect Channel**
3. Authorize with your Google account
4. Your YouTube channel appears in the list
5. Go to **Upload Video** to upload and schedule!

---

## Step 5 — Application Flow

### Connecting a channel

```
User → "Connect Channel" → Google OAuth → YouTube API (fetch channel info)
     → Saves credentials in YouTubeChannel model → Channel appears in list
```

### Uploading a video

```
User fills form → POST /upload/ → VideoUploadForm validates →
Video saved as STATUS_UPLOADING → youtube_service.upload_video_to_youtube() →
  - Builds metadata body with scheduledAt (if set)
  - Uploads via resumable MediaFileUpload (chunked, handles large files)
  - Uploads thumbnail via thumbnails().set()
→ Video saved with youtube_video_id + STATUS_SCHEDULED/PUBLISHED
→ Redirect to dashboard with success message
```

---

## Database Models

### `YouTubeChannel`

| Field | Description |
|-------|-------------|
| `channel_id` | YouTube channel ID (unique) |
| `title` | Channel display name |
| `thumbnail_url` | Channel avatar URL |
| `access_token` | OAuth access token (refreshed automatically) |
| `refresh_token` | OAuth refresh token |
| `client_id/secret` | Google app credentials |
| `scopes` | JSON list of granted scopes |

### `Video`

| Field | Description |
|-------|-------------|
| `channel` | FK → YouTubeChannel |
| `title/description/tags` | YouTube metadata |
| `video_file` | Uploaded video (local) |
| `thumbnail_file` | Uploaded thumbnail (local) |
| `scheduled_publish_at` | Datetime for YouTube's publishAt |
| `privacy_status` | private / unlisted / public |
| `youtube_video_id` | Assigned by YouTube after upload |
| `status` | pending / uploading / scheduled / published / failed |

### `UploadLog`

Timestamped log entries linked to a Video. Levels: info, success, warning, error.

---

## Configuration Reference

| `.env` key | Default | Description |
|------------|---------|-------------|
| `SECRET_KEY` | — | **Required.** Django secret key |
| `DEBUG` | `True` | Set `False` in production |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hosts |
| `GOOGLE_CLIENT_SECRETS_FILE` | `client_secrets.json` | Path to secrets file |
| `GOOGLE_OAUTH_REDIRECT_URI` | `http://localhost:8000/auth/callback/` | Must match Google Console |

---

## Handling Large Video Uploads

The app uses the YouTube API's **resumable upload** protocol with 10 MB chunks (`MediaFileUpload(..., resumable=True)`). This handles files up to YouTube's 256 GB limit.

Django is configured to accept up to 5 GB uploads:
```python
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024 * 1024
```

For production, consider streaming directly to YouTube rather than saving locally first (advanced: pipe the upload stream).

---

## Production Deployment

### Using gunicorn + nginx (basic)

```bash
# .env changes:
DEBUG=False
ALLOWED_HOSTS=yourdomain.com
SECRET_KEY=a-real-secret-key

# Collect static files:
python manage.py collectstatic

# Run:
gunicorn ytscheduler.wsgi:application --bind 0.0.0.0:8000 --workers 4 \
  --timeout 3600  # Long timeout for video uploads
```

### Add your production domain to Google Console

In Google Cloud Console → Credentials → your OAuth client:
- Add `https://yourdomain.com/auth/callback/` to authorized redirect URIs

### HTTPS

Use Certbot / Let's Encrypt. Remove `OAUTHLIB_INSECURE_TRANSPORT=1` from `auth_views.py`.

---

## Troubleshooting

**"redirect_uri_mismatch"** — The redirect URI in your Google Console doesn't match `GOOGLE_OAUTH_REDIRECT_URI` in `.env`. They must be identical.

**"Access blocked: This app's request is invalid"** — Your OAuth consent screen is in Testing mode and your Google account isn't in the test users list.

**Large file upload timeout in dev** — The dev server has a request timeout. For very large files, use gunicorn with `--timeout 3600`.

**Token expired** — Credentials auto-refresh. If refresh fails, disconnect and reconnect the channel.

**"quota exceeded"** — YouTube Data API has daily quota limits. Uploads cost 1600 units each. Default quota is 10,000 units/day. Request an increase in Google Cloud Console if needed.

---

## File Size Limits on nginx

If deploying with nginx, add to your config:
```nginx
client_max_body_size 5G;
proxy_read_timeout 3600s;
proxy_send_timeout 3600s;
```
