from django.urls import path
from ytscheduler import auth_views

urlpatterns = [
    path('login/', auth_views.login_view, name='login'),
    path('logout/', auth_views.logout_view, name='logout'),
    path('google/', auth_views.google_oauth_start, name='google_oauth_start'),
    path('callback/', auth_views.google_oauth_callback, name='google_oauth_callback'),
]