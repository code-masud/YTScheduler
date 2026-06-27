from django.contrib import admin
from .models import YouTubeChannel


@admin.register(YouTubeChannel)
class YouTubeChannelAdmin(admin.ModelAdmin):
    list_display = ['title', 'channel_id', 'is_active', 'connected_at']
    readonly_fields = ['connected_at', 'updated_at']
    exclude = ['access_token', 'refresh_token', 'client_secret']
    list_per_page = 10
