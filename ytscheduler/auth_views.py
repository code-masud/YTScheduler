import json
import os
import logging
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib import messages
from django.conf import settings
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

# Allow HTTP for local dev
os.environ.setdefault('OAUTHLIB_INSECURE_TRANSPORT', '1')


def _build_flow(state=None):
    """Build Google OAuth flow from client secrets file."""
    flow = Flow.from_client_secrets_file(
        settings.GOOGLE_CLIENT_SECRETS_FILE,
        scopes=settings.GOOGLE_OAUTH_SCOPES,
        state=state,
    )
    flow.redirect_uri = settings.GOOGLE_OAUTH_REDIRECT_URI
    return flow


def login_view(request):
    """Simple single-user login page."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect(request.GET.get('next', 'dashboard'))
        else:
            messages.error(request, 'Invalid username or password.')

    return render(request, 'login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


def google_oauth_start(request):
    """Start the Google OAuth flow to connect a YouTube channel."""
    if not request.user.is_authenticated:
        return redirect('login')

    flow = _build_flow()
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='false',
        prompt='consent',
    )
    request.session['oauth_state'] = state
    return redirect(authorization_url)


def google_oauth_callback(request):
    """Handle the Google OAuth callback and save channel credentials."""
    if not request.user.is_authenticated:
        return redirect('login')

    state = request.session.get('oauth_state')
    if not state:
        messages.error(request, 'OAuth state missing. Please try again.')
        return redirect('channel_list')

    try:
        flow = _build_flow(state=state)
        flow.fetch_token(authorization_response=request.build_absolute_uri())
        credentials = flow.credentials

        # Get channel info from YouTube API
        youtube = build('youtube', 'v3', credentials=credentials)
        response = youtube.channels().list(part='snippet', mine=True).execute()

        if not response.get('items'):
            messages.error(request, 'No YouTube channel found for this Google account.')
            return redirect('channel_list')

        channel_data = response['items'][0]
        channel_id = channel_data['id']
        channel_title = channel_data['snippet']['title']
        channel_thumbnail = channel_data['snippet'].get('thumbnails', {}).get('default', {}).get('url', '')

        # Save or update the channel
        from channels.models import YouTubeChannel
        channel, created = YouTubeChannel.objects.update_or_create(
            channel_id=channel_id,
            defaults={
                'title': channel_title,
                'thumbnail_url': channel_thumbnail,
                'access_token': credentials.token,
                'refresh_token': credentials.refresh_token or '',
                'token_uri': credentials.token_uri,
                'client_id': credentials.client_id,
                'client_secret': credentials.client_secret,
                'scopes': json.dumps(list(credentials.scopes or [])),
                'is_active': True,
            }
        )

        action = 'connected' if created else 'reconnected'
        messages.success(request, f'Channel "{channel_title}" {action} successfully!')
        logger.info(f'YouTube channel {channel_id} ({channel_title}) {action}.')

    except Exception as e:
        logger.error(f'OAuth callback error: {e}', exc_info=True)
        messages.error(request, f'Failed to connect channel: {str(e)}')

    return redirect('channel_list')
