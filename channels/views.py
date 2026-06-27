import logging
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import YouTubeChannel

logger = logging.getLogger(__name__)


@login_required
def channel_list(request):
    """Show all connected YouTube channels."""
    channels = YouTubeChannel.objects.all()
    return render(request, 'channels/list.html', {'channels': channels})


@login_required
def channel_disconnect(request, pk):
    """Disconnect (delete) a YouTube channel."""
    channel = get_object_or_404(YouTubeChannel, pk=pk)
    if request.method == 'POST':
        title = channel.title
        channel.delete()
        messages.success(request, f'Channel "{title}" disconnected.')
    return redirect('channel_list')
