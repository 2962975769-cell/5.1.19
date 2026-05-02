from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.core.mail import send_mail
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.tokens import default_token_generator
from django.conf import settings

from .forms import (
    UserRegistrationForm, UserLoginForm, UserProfileForm,
    PasswordResetRequestForm, PasswordResetForm
)

User = get_user_model()


def register(request):
    """
    用户注册视图
    """
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, '注册成功！欢迎加入智能植物养护社区。')
            return redirect('dashboard')
        else:
            messages.error(request, '注册失败，请检查输入信息。')
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def user_login(request):
    """
    用户登录视图
    """
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'欢迎回来，{user.username}！')
                next_page = request.GET.get('next', 'dashboard')
                return redirect(next_page)
        else:
            messages.error(request, '用户名或密码错误。')
    else:
        form = UserLoginForm()

    return render(request, 'accounts/login.html', {'form': form})


def user_logout(request):
    """
    用户登出视图
    """
    logout(request)
    messages.success(request, '已成功登出。')
    return redirect('home')


@login_required
def profile(request):
    """
    用户个人中心视图
    """
    user = request.user
    plants = user.plants.all()[:5]  # 最近的5个植物
    
    # 获取用户的警报信息
    from community.models import Alert
    active_alerts = Alert.objects.filter(plant__user=user, is_active=True)[:5]
    
    # 获取用户的社区帖子
    from community.models import Post
    recent_posts = Post.objects.filter(author=user).order_by('-created_at')[:5]

    context = {
        'user': user,
        'plants': plants,
        'active_alerts': active_alerts,
        'recent_posts': recent_posts,
    }
    return render(request, 'accounts/profile.html', context)


@login_required
def edit_profile(request):
    """
    编辑用户资料视图
    """
    user = request.user
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, '资料更新成功！')
            return redirect('accounts:profile')
        else:
            messages.error(request, '资料更新失败，请检查输入。')
    else:
        form = UserProfileForm(instance=user)

    return render(request, 'accounts/edit_profile.html', {'form': form})


def password_reset_request(request):
    """
    密码重置请求视图
    """
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            try:
                user = User.objects.get(email=email)
                token = default_token_generator.make_token(user)
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                
                reset_url = request.build_absolute_uri(
                    reverse('accounts:password_reset_confirm', kwargs={'uidb64': uid, 'token': token})
                )
                
                # 发送重置邮件
                subject = '智能植物养护社区 - 密码重置请求'
                message = f'''
                尊敬的用户 {user.username}：
                
                您收到此邮件是因为您请求重置密码。
                
                请点击以下链接重置密码：
                {reset_url}
                
                如果您没有请求重置密码，请忽略此邮件。
                
                此链接将在24小时后过期。
                
                此致
                智能植物养护社区团队
                '''
                
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [email],
                    fail_silently=False,
                )
                
                messages.success(request, '密码重置链接已发送到您的邮箱，请查收。')
                return redirect('accounts:login')
            except User.DoesNotExist:
                messages.error(request, '该邮箱未注册。')
    else:
        form = PasswordResetRequestForm()

    return render(request, 'accounts/password_reset_request.html', {'form': form})


def password_reset_confirm(request, uidb64, token):
    """
    密码重置确认视图
    """
    if request.user.is_authenticated:
        return redirect('dashboard')

    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if request.method == 'POST':
            form = PasswordResetForm(request.POST)
            if form.is_valid():
                new_password = form.cleaned_data.get('new_password1')
                user.set_password(new_password)
                user.save()
                messages.success(request, '密码重置成功！请使用新密码登录。')
                return redirect('accounts:login')
            else:
                messages.error(request, '密码重置失败，请检查输入。')
        else:
            form = PasswordResetForm()

        return render(request, 'accounts/password_reset_confirm.html', {'form': form})
    else:
        messages.error(request, '密码重置链接无效或已过期。')
        return redirect('accounts:password_reset_request')


@login_required
def change_password(request):
    """
    修改密码视图
    """
    if request.method == 'POST':
        from django.contrib.auth.forms import PasswordChangeForm
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, '密码修改成功！')
            return redirect('accounts:profile')
        else:
            messages.error(request, '密码修改失败，请检查输入。')
    else:
        from django.contrib.auth.forms import PasswordChangeForm
        form = PasswordChangeForm(request.user)

    return render(request, 'accounts/change_password.html', {'form': form})
