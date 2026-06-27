"""
YouTube Upload Service
Handles video + thumbnail upload using YouTube Data API v3.
Videos are uploaded immediately as 'private' with a scheduledStartTime
so YouTube automatically publishes them at the requested time.
"""
import logging
import os
from datetime import timezone as dt_timezone

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseUpload
from googleapiclient.errors import HttpError
import io

logger = logging.getLogger(__name__)

YOUTUBE_UPLOAD_SCOPE = 'https://www.googleapis.com/auth/youtube.upload'
RESUMABLE_CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB chunks


def upload_video_to_youtube(video):
    """
    Upload a video to YouTube immediately as private/scheduled.

    Args:
        video: Video model instance (already saved with file paths)

    Returns:
        dict with youtube_video_id and youtube_url on success.
    Raises:
        Exception on failure.
    """
    channel = video.channel
    credentials = channel.get_credentials()
    youtube = build('youtube', 'v3', credentials=credentials)

    # --- Build snippet ---
    snippet = {
        'title': video.title,
        'description': video.description,
        'tags': video.get_tags_list(),
        'categoryId': video.category_id,
    }

    # --- Build status ---
    status_body = {'selfDeclaredMadeForKids': False}

    if video.scheduled_publish_at:
        # Scheduled publishing: set to private + publishAt
        publish_at = video.scheduled_publish_at
        if publish_at.tzinfo is None:
            publish_at = publish_at.replace(tzinfo=dt_timezone.utc)
        status_body['privacyStatus'] = 'private'
        status_body['publishAt'] = publish_at.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    else:
        # No schedule — use chosen privacy status
        status_body['privacyStatus'] = video.privacy_status

    body = {
        'snippet': snippet,
        'status': status_body,
    }

    # --- Upload video file ---
    video_path = video.video_file.path
    if not os.path.exists(video_path):
        raise FileNotFoundError(f'Video file not found: {video_path}')

    file_size = os.path.getsize(video_path)
    logger.info(f'Starting upload for video "{video.title}" ({file_size / 1024 / 1024:.1f} MB)')

    media = MediaFileUpload(
        video_path,
        mimetype='video/*',
        resumable=True,
        chunksize=RESUMABLE_CHUNK_SIZE,
    )

    insert_request = youtube.videos().insert(
        part='snippet,status',
        body=body,
        media_body=media,
    )

    # Execute resumable upload
    response = None
    while response is None:
        status_obj, response = insert_request.next_chunk()
        if status_obj:
            pct = int(status_obj.progress() * 100)
            logger.info(f'Upload progress: {pct}%')

    youtube_video_id = response['id']
    youtube_url = f'https://www.youtube.com/watch?v={youtube_video_id}'
    logger.info(f'Video uploaded successfully: {youtube_url}')

    # --- Upload thumbnail if provided ---
    if video.thumbnail_file:
        try:
            upload_thumbnail(youtube, youtube_video_id, video.thumbnail_file.path)
            logger.info(f'Thumbnail uploaded for video {youtube_video_id}')
        except Exception as e:
            logger.warning(f'Thumbnail upload failed (non-fatal): {e}')
            video.add_log(f'Thumbnail upload failed: {e}', level='warning')

    return {
        'youtube_video_id': youtube_video_id,
        'youtube_url': youtube_url,
    }


def upload_thumbnail(youtube, video_id, thumbnail_path):
    """Upload a thumbnail image to a YouTube video."""
    if not os.path.exists(thumbnail_path):
        raise FileNotFoundError(f'Thumbnail not found: {thumbnail_path}')

    ext = os.path.splitext(thumbnail_path)[1].lower()
    mime_map = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png'}
    mimetype = mime_map.get(ext, 'image/jpeg')

    media = MediaFileUpload(thumbnail_path, mimetype=mimetype, resumable=False)
    youtube.thumbnails().set(videoId=video_id, media_body=media).execute()


def get_channel_videos(channel, max_results=50):
    """Fetch a list of the channel's recent YouTube videos."""
    credentials = channel.get_credentials()
    youtube = build('youtube', 'v3', credentials=credentials)

    response = youtube.search().list(
        part='snippet',
        forMine=True,
        type='video',
        maxResults=max_results,
        order='date',
    ).execute()

    return response.get('items', [])