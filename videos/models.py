from django.db import models
from channels.models import YouTubeChannel


class UploadLog(models.Model):
    """Log entry for upload events."""
    LEVEL_INFO = 'info'
    LEVEL_WARNING = 'warning'
    LEVEL_ERROR = 'error'
    LEVEL_SUCCESS = 'success'
    LEVEL_CHOICES = [
        (LEVEL_INFO, 'Info'),
        (LEVEL_WARNING, 'Warning'),
        (LEVEL_ERROR, 'Error'),
        (LEVEL_SUCCESS, 'Success'),
    ]

    message = models.TextField()
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default=LEVEL_INFO)
    created_at = models.DateTimeField(auto_now_add=True)
    video = models.ForeignKey('Video', null=True, blank=True, on_delete=models.SET_NULL, related_name='logs')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'[{self.level.upper()}] {self.message[:60]}'


class Video(models.Model):
    """Represents a video upload job."""

    STATUS_PENDING = 'pending'
    STATUS_UPLOADING = 'uploading'
    STATUS_SCHEDULED = 'scheduled'
    STATUS_PUBLISHED = 'published'
    STATUS_FAILED = 'failed'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_UPLOADING, 'Uploading'),
        (STATUS_SCHEDULED, 'Scheduled'),
        (STATUS_PUBLISHED, 'Published'),
        (STATUS_FAILED, 'Failed'),
    ]

    PRIVACY_PRIVATE = 'private'
    PRIVACY_UNLISTED = 'unlisted'
    PRIVACY_PUBLIC = 'public'
    PRIVACY_CHOICES = [
        (PRIVACY_PRIVATE, 'Private'),
        (PRIVACY_UNLISTED, 'Unlisted'),
        (PRIVACY_PUBLIC, 'Public'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='videos')

    # YouTube video categories (static list — these IDs rarely change)
    CATEGORY_CHOICES = [
        ('1',  'Film & Animation'),
        ('2',  'Autos & Vehicles'),
        ('10', 'Music'),
        ('15', 'Pets & Animals'),
        ('17', 'Sports'),
        ('18', 'Short Movies'),
        ('19', 'Travel & Events'),
        ('20', 'Gaming'),
        ('21', 'Videoblogging'),
        ('22', 'People & Blogs'),
        ('23', 'Comedy'),
        ('24', 'Entertainment'),
        ('25', 'News & Politics'),
        ('26', 'Howto & Style'),
        ('27', 'Education'),
        ('28', 'Science & Technology'),
        ('29', 'Nonprofits & Activism'),
    ]

    # Metadata
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    tags = models.CharField(max_length=500, blank=True, help_text='Comma-separated tags')
    category_id = models.CharField(max_length=4, choices=CATEGORY_CHOICES, default='22')

    # Files
    video_file = models.FileField(upload_to='videos/', blank=True)
    thumbnail_file = models.ImageField(upload_to='thumbnails/', blank=True, null=True)

    # Scheduling
    scheduled_publish_at = models.DateTimeField(null=True, blank=True)
    privacy_status = models.CharField(max_length=10, choices=PRIVACY_CHOICES, default=PRIVACY_PRIVATE)

    # YouTube response
    youtube_video_id = models.CharField(max_length=20, blank=True)
    youtube_url = models.URLField(blank=True)

    # Status
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_PENDING)
    error_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} → {self.channel.title} [{self.status}]'

    def get_tags_list(self):
        if not self.tags:
            return []
        return [t.strip() for t in self.tags.split(',') if t.strip()]

    @property
    def status_badge_class(self):
        return {
            self.STATUS_PENDING: 'badge-pending',
            self.STATUS_UPLOADING: 'badge-uploading',
            self.STATUS_SCHEDULED: 'badge-scheduled',
            self.STATUS_PUBLISHED: 'badge-published',
            self.STATUS_FAILED: 'badge-failed',
        }.get(self.status, 'badge-pending')

    def add_log(self, message, level=UploadLog.LEVEL_INFO):
        UploadLog.objects.create(video=self, message=message, level=level)