import logging
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q

from .forms import UserCreateForm, UserEditForm, PasswordChangeForm

logger = logging.getLogger(__name__)


def _superuser_required(view_func):
    """Decorator: login + superuser only."""
    from functools import wraps
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not request.user.is_superuser:
            messages.error(request, 'You need superuser access to manage users.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


@_superuser_required
def user_list(request):
    qs = User.objects.all().order_by('username')

    search = request.GET.get('q', '').strip()
    role_filter = request.GET.get('role', '')
    status_filter = request.GET.get('status', '')

    if search:
        qs = qs.filter(
            Q(username__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search)
        )
    if role_filter == 'superuser':
        qs = qs.filter(is_superuser=True)
    elif role_filter == 'staff':
        qs = qs.filter(is_staff=True, is_superuser=False)
    elif role_filter == 'regular':
        qs = qs.filter(is_staff=False, is_superuser=False)

    if status_filter == 'active':
        qs = qs.filter(is_active=True)
    elif status_filter == 'inactive':
        qs = qs.filter(is_active=False)

    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get('page'))

    return render(request, 'users/list.html', {
        'page_obj': page,
        'search': search,
        'role_filter': role_filter,
        'status_filter': status_filter,
        'total': qs.count(),
    })


@_superuser_required
def user_create(request):
    if request.method == 'POST':
        form = UserCreateForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'User "{user.username}" created successfully.')
            return redirect('user_list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = UserCreateForm(initial={'is_active': True})

    return render(request, 'users/form.html', {
        'form': form,
        'form_title': 'Add New User',
        'submit_label': 'Create User',
        'is_create': True,
    })


@_superuser_required
def user_edit(request, pk):
    target = get_object_or_404(User, pk=pk)

    if request.method == 'POST':
        form = UserEditForm(request.POST, instance=target)
        if form.is_valid():
            form.save()
            messages.success(request, f'User "{target.username}" updated.')
            return redirect('user_detail', pk=pk)
        messages.error(request, 'Please fix the errors below.')
    else:
        form = UserEditForm(instance=target)

    return render(request, 'users/form.html', {
        'form': form,
        'target_user': target,
        'form_title': f'Edit User — {target.username}',
        'submit_label': 'Save Changes',
        'is_create': False,
    })


@_superuser_required
def user_detail(request, pk):
    target = get_object_or_404(User, pk=pk)
    return render(request, 'users/detail.html', {'target_user': target})


@_superuser_required
def user_password(request, pk):
    target = get_object_or_404(User, pk=pk)

    if request.method == 'POST':
        form = PasswordChangeForm(request.POST)
        if form.is_valid():
            target.set_password(form.cleaned_data['password1'])
            target.save()
            messages.success(request, f'Password updated for "{target.username}".')
            return redirect('user_detail', pk=pk)
        messages.error(request, 'Please fix the errors below.')
    else:
        form = PasswordChangeForm()

    return render(request, 'users/password.html', {
        'form': form,
        'target_user': target,
    })


@_superuser_required
def user_delete(request, pk):
    target = get_object_or_404(User, pk=pk)

    if target == request.user:
        messages.error(request, 'You cannot delete your own account.')
        return redirect('user_detail', pk=pk)

    if request.method == 'POST':
        username = target.username
        target.delete()
        messages.success(request, f'User "{username}" deleted.')
        return redirect('user_list')

    return redirect('user_detail', pk=pk)


@login_required
def user_profile(request):
    """The logged-in user can view/edit their own profile."""
    if request.method == 'POST':
        form = UserEditForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated.')
            return redirect('user_profile')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = UserEditForm(instance=request.user)

    return render(request, 'users/profile.html', {'form': form})


@login_required
def user_profile_password(request):
    """Logged-in user changes their own password."""
    if request.method == 'POST':
        form = PasswordChangeForm(request.POST)
        if form.is_valid():
            request.user.set_password(form.cleaned_data['password1'])
            request.user.save()
            messages.success(request, 'Password changed. Please log in again.')
            return redirect('login')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = PasswordChangeForm()

    return render(request, 'users/profile_password.html', {'form': form})