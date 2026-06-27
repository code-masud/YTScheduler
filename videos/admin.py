from django.contrib import admin
from .models import Video, UploadLog


class UploadLogInline(admin.TabularInline):
    model = UploadLog
    extra = 0
    readonly_fields = ['level', 'message', 'created_at']
    can_delete = False


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ['title', 'channel', 'status', 'scheduled_publish_at', 'created_at']
    list_filter = ['status', 'channel']
    search_fields = ['title', 'description']
    readonly_fields = ['created_at', 'updated_at', 'youtube_video_id', 'youtube_url']
    inlines = [UploadLogInline]
    list_per_page = 10


@admin.register(UploadLog)
class UploadLogAdmin(admin.ModelAdmin):
    list_display = ['level', 'message', 'video', 'created_at']
    list_filter = ['level']
    readonly_fields = ['created_at']
    list_per_page = 10
