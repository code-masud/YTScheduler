from django.urls import path
from users import views

urlpatterns = [
    path('users/',                      views.user_list,             name='user_list'),
    path('users/new/',                  views.user_create,           name='user_create'),
    path('users/<int:pk>/',             views.user_detail,           name='user_detail'),
    path('users/<int:pk>/edit/',        views.user_edit,             name='user_edit'),
    path('users/<int:pk>/password/',    views.user_password,         name='user_password'),
    path('users/<int:pk>/delete/',      views.user_delete,           name='user_delete'),
    path('profile/',                    views.user_profile,          name='user_profile'),
    path('profile/password/',           views.user_profile_password, name='user_profile_password'),
]