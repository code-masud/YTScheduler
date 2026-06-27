import json
import logging
from django.db import models
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

logger = logging.getLogger(__name__)


class YouTubeChannel(models.Model):
    """Stores OAuth credentials and info for a connected YouTube channel."""

    channel_id = models.CharField(max_length=64, unique=True)
    title = models.CharField(max_length=255)
    thumbnail_url = models.URLField(blank=True)

    # OAuth credential fields
    access_token = models.TextField()
    refresh_token = models.TextField(blank=True)
    token_uri = models.CharField(max_length=255, default='https://oauth2.googleapis.com/token')
    client_id = models.CharField(max_length=255)
    client_secret = models.CharField(max_length=255)
    scopes = models.TextField(default='[]')  # JSON list

    is_active = models.BooleanField(default=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['title']

    def __str__(self):
        return f'{self.title} ({self.channel_id})'

    def get_credentials(self):
        """Build and refresh Google OAuth credentials."""
        scopes = json.loads(self.scopes)
        creds = Credentials(
            token=self.access_token,
            refresh_token=self.refresh_token,
            token_uri=self.token_uri,
            client_id=self.client_id,
            client_secret=self.client_secret,
            scopes=scopes,
        )
        # Refresh if expired
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                self.access_token = creds.token
                self.save(update_fields=['access_token', 'updated_at'])
                logger.info(f'Refreshed token for channel {self.channel_id}')
            except Exception as e:
                logger.error(f'Failed to refresh token for channel {self.channel_id}: {e}')
                raise
        return creds
