from django.urls import path
from channels import views

urlpatterns = [
    path('channels/', views.channel_list, name='channel_list'),
    path('channels/<int:pk>/disconnect/', views.channel_disconnect, name='channel_disconnect'),
]
