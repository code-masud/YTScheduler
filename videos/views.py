import logging
import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone

from channels.models import YouTubeChannel
from .models import Video, UploadLog
from .forms import VideoUploadForm
from .youtube_service import upload_video_to_youtube

logger = logging.getLogger(__name__)


@login_required
def dashboard(request):
    """Main dashboard: overview of all videos and recent logs."""
    videos = Video.objects.select_related('channel').all()
    recent_logs = UploadLog.objects.select_related('video').all()[:5]

    stats = {
        'total': videos.count(),
        'scheduled': videos.filter(status=Video.STATUS_SCHEDULED).count(),
        'uploaded': videos.filter(status__in=[Video.STATUS_SCHEDULED, Video.STATUS_PUBLISHED]).count(),
        'failed': videos.filter(status=Video.STATUS_FAILED).count(),
        'channels': YouTubeChannel.objects.count(),
    }

    return render(request, 'dashboard/index.html', {
        'videos': videos[:5],
        'recent_logs': recent_logs,
        'stats': stats,
    })


@login_required
def video_upload(request):
    """Upload a new video with scheduling."""
    channels = YouTubeChannel.objects.all()

    if not channels.exists():
        messages.warning(request, 'You need to connect at least one YouTube channel before uploading.')
        return redirect('channel_list')

    if request.method == 'POST':
        form = VideoUploadForm(request.POST, request.FILES)
        if form.is_valid():
            video = form.save(commit=False)
            video.status = Video.STATUS_UPLOADING
            video.save()
            video.add_log(f'Upload started for "{video.title}"', level='info')

            try:
                result = upload_video_to_youtube(video)
                video.youtube_video_id = result['youtube_video_id']
                video.youtube_url = result['youtube_url']
                video.status = Video.STATUS_SCHEDULED if video.scheduled_publish_at else Video.STATUS_PUBLISHED
                video.error_message = ''
                video.save()

                if video.scheduled_publish_at:
                    video.add_log(
                        f'Video uploaded and scheduled for {video.scheduled_publish_at.strftime("%Y-%m-%d %H:%M UTC")}',
                        level='success',
                    )
                    messages.success(
                        request,
                        f'"{video.title}" uploaded and scheduled for '
                        f'{video.scheduled_publish_at.strftime("%b %d, %Y at %H:%M UTC")}!'
                    )
                else:
                    video.add_log('Video uploaded successfully as private.', level='success')
                    messages.success(request, f'"{video.title}" uploaded successfully!')

                return redirect('dashboard')

            except Exception as e:
                logger.error(f'Upload failed for video {video.pk}: {e}', exc_info=True)
                video.status = Video.STATUS_FAILED
                video.error_message = str(e)
                video.save()
                video.add_log(f'Upload failed: {e}', level='error')
                messages.error(request, f'Upload failed: {e}')
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = VideoUploadForm()

    return render(request, 'videos/upload.html', {'form': form, 'channels': channels})


@login_required
def video_detail(request, pk):
    """Detailed view of a single video."""
    video = get_object_or_404(Video.objects.select_related('channel'), pk=pk)
    logs = video.logs.all()[:30]
    return render(request, 'videos/detail.html', {'video': video, 'logs': logs})


@login_required
def video_delete(request, pk):
    """Delete a video record and its local video/thumbnail files."""
    video = get_object_or_404(Video, pk=pk)
    if request.method == 'POST':
        title = video.title

        if video.video_file:
            try:
                path = video.video_file.path
                if os.path.isfile(path):
                    os.remove(path)
            except Exception as e:
                logger.warning(f'Could not delete video file for "{title}": {e}')

        if video.thumbnail_file:
            try:
                path = video.thumbnail_file.path
                if os.path.isfile(path):
                    os.remove(path)
            except Exception as e:
                logger.warning(f'Could not delete thumbnail for "{title}": {e}')

        video.delete()
        messages.success(request, f'"{title}" removed from dashboard and local files deleted.')
    return redirect('dashboard')


@login_required
def video_retry(request, pk):
    """Retry a failed upload."""
    video = get_object_or_404(Video, pk=pk)
    if video.status != Video.STATUS_FAILED:
        messages.warning(request, 'Only failed uploads can be retried.')
        return redirect('video_detail', pk=pk)

    video.status = Video.STATUS_UPLOADING
    video.error_message = ''
    video.save()
    video.add_log('Retrying upload...', level='info')

    try:
        result = upload_video_to_youtube(video)
        video.youtube_video_id = result['youtube_video_id']
        video.youtube_url = result['youtube_url']
        video.status = Video.STATUS_SCHEDULED if video.scheduled_publish_at else Video.STATUS_PUBLISHED
        video.save()
        video.add_log('Retry successful!', level='success')
        messages.success(request, f'"{video.title}" uploaded successfully!')
    except Exception as e:
        logger.error(f'Retry failed for video {pk}: {e}', exc_info=True)
        video.status = Video.STATUS_FAILED
        video.error_message = str(e)
        video.save()
        video.add_log(f'Retry failed: {e}', level='error')
        messages.error(request, f'Retry failed: {e}')

    return redirect('video_detail', pk=pk)


@login_required
def api_video_status(request, pk):
    """AJAX endpoint: return current status of a video."""
    video = get_object_or_404(Video, pk=pk)
    return JsonResponse({
        'status': video.status,
        'youtube_video_id': video.youtube_video_id,
        'youtube_url': video.youtube_url,
        'error_message': video.error_message,
    })


@login_required
def video_list(request):
    """Paginated, filterable list of all videos."""
    from django.core.paginator import Paginator
    qs = Video.objects.select_related('channel').all()

    status_filter = request.GET.get('status', '')
    channel_filter = request.GET.get('channel', '')
    search = request.GET.get('q', '').strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if channel_filter:
        qs = qs.filter(channel__pk=channel_filter)
    if search:
        qs = qs.filter(title__icontains=search)

    paginator = Paginator(qs, 10)
    page = paginator.get_page(request.GET.get('page'))

    return render(request, 'videos/list.html', {
        'page_obj': page,
        'status_choices': Video.STATUS_CHOICES,
        'channels': YouTubeChannel.objects.all(),
        'status_filter': status_filter,
        'channel_filter': channel_filter,
        'search': search,
        'total': qs.count(),
    })


@login_required
def log_list(request):
    """Paginated, filterable activity log."""
    from django.core.paginator import Paginator
    qs = UploadLog.objects.select_related('video', 'video__channel').all()

    level_filter = request.GET.get('level', '')
    search = request.GET.get('q', '').strip()

    if level_filter:
        qs = qs.filter(level=level_filter)
    if search:
        qs = qs.filter(message__icontains=search)

    paginator = Paginator(qs, 10)
    page = paginator.get_page(request.GET.get('page'))

    return render(request, 'videos/logs.html', {
        'page_obj': page,
        'level_choices': UploadLog.LEVEL_CHOICES,
        'level_filter': level_filter,
        'search': search,
        'total': qs.count(),
    })