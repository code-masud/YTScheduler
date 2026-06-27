from django.urls import path
from videos import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('upload/', views.video_upload, name='video_upload'),
    path('videos/', views.video_list, name='video_list'),
    path('videos/<int:pk>/', views.video_detail, name='video_detail'),
    path('videos/<int:pk>/delete/', views.video_delete, name='video_delete'),
    path('videos/<int:pk>/retry/', views.video_retry, name='video_retry'),
    path('logs/', views.log_list, name='log_list'),
    path('api/videos/<int:pk>/status/', views.api_video_status, name='api_video_status'),
]