from django import forms
from .models import Video
from channels.models import YouTubeChannel


class VideoUploadForm(forms.ModelForm):
    channel = forms.ModelChoiceField(
        queryset=YouTubeChannel.objects.all(),
        empty_label='— Select a channel —',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    title = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Enter video title...'}),
    )
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-textarea',
            'rows': 4,
            'placeholder': 'Describe your video...',
        }),
    )
    tags = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'tag1, tag2, tag3',
        }),
        help_text='Comma-separated tags',
    )
    category_id = forms.ChoiceField(
        choices=Video.CATEGORY_CHOICES,
        initial='22',
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='Category',
    )
    video_file = forms.FileField(
        widget=forms.FileInput(attrs={'class': 'file-input', 'accept': 'video/*'}),
    )
    thumbnail_file = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'file-input', 'accept': 'image/jpeg,image/png'}),
    )
    scheduled_publish_at = forms.DateTimeField(
        required=False,
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(
            attrs={'class': 'form-input', 'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M',
        ),
        help_text='Leave blank to upload as private (no schedule)',
    )
    privacy_status = forms.ChoiceField(
        choices=Video.PRIVACY_CHOICES,
        initial=Video.PRIVACY_PRIVATE,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text='Only used when no schedule is set',
    )

    class Meta:
        model = Video
        fields = [
            'channel', 'title', 'description', 'tags', 'category_id',
            'video_file', 'thumbnail_file',
            'scheduled_publish_at', 'privacy_status',
        ]

    def clean_title(self):
        title = self.cleaned_data.get('title', '').strip()
        if not title:
            raise forms.ValidationError('Title is required.')
        return title

    def clean_tags(self):
        tags = self.cleaned_data.get('tags', '')
        tag_list = [t.strip() for t in tags.split(',') if t.strip()]
        if len(tag_list) > 500:
            raise forms.ValidationError('Too many tags (max 500 characters total).')
        return ', '.join(tag_list)