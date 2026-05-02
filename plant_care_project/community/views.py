from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.db.models import Q, Count
from datetime import datetime, timedelta

from .models import Post, Comment, Like, Alert, Tag, Bookmark, Follow, Notification
from plants.models import Plant


@login_required
def community_home(request):
    """
    社区首页视图
    """
    # 获取帖子
    post_type = request.GET.get('type', 'all')
    sort_by = request.GET.get('sort', 'newest')
    
    posts = Post.objects.filter(status='published')
    
    # 筛选类型
    if post_type != 'all':
        posts = posts.filter(post_type=post_type)
    
    # 排序
    if sort_by == 'newest':
        posts = posts.order_by('-is_pinned', '-created_at')
    elif sort_by == 'popular':
        posts = posts.order_by('-is_pinned', '-like_count', '-view_count')
    elif sort_by == 'commented':
        posts = posts.order_by('-is_pinned', '-last_comment_at', '-comment_count')
    
    # 分页
    paginator = Paginator(posts, 20)
    page = request.GET.get('page')
    posts_page = paginator.get_page(page)
    
    # 获取热门标签
    hot_tags = Tag.objects.order_by('-use_count')[:10]
    
    # 获取活跃用户
    active_users = Post.objects.values('author').annotate(
        post_count=Count('id')
    ).order_by('-post_count')[:10]
    
    # 获取活跃警报
    active_alerts = Alert.objects.filter(
        is_active=True,
        is_public=True
    ).order_by('-created_at')[:10]
    
    # 统计信息
    stats = {
        'total_posts': Post.objects.filter(status='published').count(),
        'total_comments': Comment.objects.filter(status='published').count(),
        'total_users': Post.objects.values('author').distinct().count(),
        'active_alerts': Alert.objects.filter(is_active=True, is_public=True).count(),
    }
    
    context = {
        'posts': posts_page,
        'post_type': post_type,
        'sort_by': sort_by,
        'hot_tags': hot_tags,
        'active_users': active_users,
        'active_alerts': active_alerts,
        'stats': stats,
        'post_types': Post.POST_TYPE_CHOICES,
    }
    return render(request, 'community/home.html', context)


@login_required
def post_detail(request, post_pk):
    """
    帖子详情视图
    """
    post = get_object_or_404(Post, pk=post_pk)
    
    # 增加浏览量
    post.increment_view_count()
    
    # 获取评论
    comments = Comment.objects.filter(
        post=post,
        status='published',
        parent__isnull=True
    ).order_by('-created_at')
    
    # 分页评论
    paginator = Paginator(comments, 20)
    page = request.GET.get('page')
    comments_page = paginator.get_page(page)
    
    # 检查用户是否点赞
    user_liked = False
    if request.user.is_authenticated:
        user_liked = Like.objects.filter(
            user=request.user,
            post=post
        ).exists()
    
    # 检查用户是否收藏
    user_bookmarked = False
    if request.user.is_authenticated:
        user_bookmarked = Bookmark.objects.filter(
            user=request.user,
            post=post
        ).exists()
    
    # 获取相关帖子
    related_posts = Post.objects.filter(
        tags__in=post.tags.all(),
        status='published'
    ).exclude(pk=post.pk).distinct()[:5]
    
    context = {
        'post': post,
        'comments': comments_page,
        'user_liked': user_liked,
        'user_bookmarked': user_bookmarked,
        'related_posts': related_posts,
    }
    return render(request, 'community/post_detail.html', context)


@login_required
def post_create(request):
    """
    创建帖子视图
    """
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()
        post_type = request.POST.get('post_type', 'experience')
        plant_pk = request.POST.get('plant')
        
        if not title or not content:
            messages.error(request, '标题和内容不能为空。')
            return redirect('community:post_create')
        
        # 创建帖子
        post = Post.objects.create(
            author=request.user,
            title=title,
            content=content,
            post_type=post_type,
            status='published',
        )
        
        # 关联植物
        if plant_pk:
            try:
                plant = Plant.objects.get(pk=plant_pk, user=request.user)
                post.plant = plant
                post.save()
            except Plant.DoesNotExist:
                pass
        
        # 处理标签
        tags_input = request.POST.get('tags', '')
        if tags_input:
            tag_names = [name.strip() for name in tags_input.split(',') if name.strip()]
            for tag_name in tag_names:
                tag, created = Tag.objects.get_or_create(
                    name=tag_name,
                    defaults={'description': ''}
                )
                post.tags.add(tag)
        
        # 处理封面图片
        if 'cover_image' in request.FILES:
            post.cover_image = request.FILES['cover_image']
            post.save()
        
        messages.success(request, '帖子发布成功！')
        return redirect('community:post_detail', post_pk=post.pk)
    
    # 获取用户的植物
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    # 获取热门标签
    hot_tags = Tag.objects.order_by('-use_count')[:15]
    
    context = {
        'user_plants': user_plants,
        'hot_tags': hot_tags,
        'post_types': Post.POST_TYPE_CHOICES,
    }
    return render(request, 'community/post_form.html', context)


@login_required
def post_edit(request, post_pk):
    """
    编辑帖子视图
    """
    post = get_object_or_404(Post, pk=post_pk, author=request.user)
    
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()
        post_type = request.POST.get('post_type', 'experience')
        
        if not title or not content:
            messages.error(request, '标题和内容不能为空。')
            return redirect('community:post_edit', post_pk=post.pk)
        
        post.title = title
        post.content = content
        post.post_type = post_type
        
        # 关联植物
        plant_pk = request.POST.get('plant')
        if plant_pk:
            try:
                plant = Plant.objects.get(pk=plant_pk, user=request.user)
                post.plant = plant
            except Plant.DoesNotExist:
                pass
        else:
            post.plant = None
        
        # 处理标签
        tags_input = request.POST.get('tags', '')
        if tags_input:
            post.tags.clear()  # 清除现有标签
            tag_names = [name.strip() for name in tags_input.split(',') if name.strip()]
            for tag_name in tag_names:
                tag, created = Tag.objects.get_or_create(
                    name=tag_name,
                    defaults={'description': ''}
                )
                post.tags.add(tag)
        
        # 处理封面图片
        if 'cover_image' in request.FILES:
            post.cover_image = request.FILES['cover_image']
        
        post.save()
        messages.success(request, '帖子更新成功！')
        return redirect('community:post_detail', post_pk=post.pk)
    
    # 获取用户的植物
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    # 获取热门标签
    hot_tags = Tag.objects.order_by('-use_count')[:15]
    
    # 获取当前标签
    current_tags = ', '.join([tag.name for tag in post.tags.all()])
    
    context = {
        'post': post,
        'user_plants': user_plants,
        'hot_tags': hot_tags,
        'current_tags': current_tags,
        'post_types': Post.POST_TYPE_CHOICES,
        'is_edit': True,
    }
    return render(request, 'community/post_form.html', context)


@login_required
@require_POST
def post_delete(request, post_pk):
    """
    删除帖子（API端点）
    """
    post = get_object_or_404(Post, pk=post_pk, author=request.user)
    
    try:
        post.status = 'archived'
        post.save()
        
        return JsonResponse({
            'success': True,
            'message': '帖子已删除。',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def toggle_like(request):
    """
    切换点赞状态（API端点）
    """
    post_pk = request.POST.get('post_pk')
    comment_pk = request.POST.get('comment_pk')
    
    try:
        if post_pk:
            post = get_object_or_404(Post, pk=post_pk)
            like, created = Like.objects.get_or_create(
                user=request.user,
                post=post,
                defaults={'target_type': 'post'}
            )
            
            if not created:
                like.delete()
                post.like_count = max(0, post.like_count - 1)
                liked = False
            else:
                post.like_count += 1
                liked = True
            
            post.save()
            
            return JsonResponse({
                'success': True,
                'liked': liked,
                'like_count': post.like_count,
            })
        
        elif comment_pk:
            comment = get_object_or_404(Comment, pk=comment_pk)
            like, created = Like.objects.get_or_create(
                user=request.user,
                comment=comment,
                defaults={'target_type': 'comment'}
            )
            
            if not created:
                like.delete()
                comment.like_count = max(0, comment.like_count - 1)
                liked = False
            else:
                comment.like_count += 1
                liked = True
            
            comment.save()
            
            return JsonResponse({
                'success': True,
                'liked': liked,
                'like_count': comment.like_count,
            })
        
        return JsonResponse({
            'success': False,
            'error': '无效的请求参数',
        }, status=400)
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def toggle_bookmark(request, post_pk):
    """
    切换收藏状态（API端点）
    """
    post = get_object_or_404(Post, pk=post_pk)
    
    try:
        bookmark, created = Bookmark.objects.get_or_create(
            user=request.user,
            post=post
        )
        
        if not created:
            bookmark.delete()
            bookmarked = False
        else:
            bookmarked = True
        
        return JsonResponse({
            'success': True,
            'bookmarked': bookmarked,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def comment_create(request, post_pk):
    """
    创建评论（API端点）
    """
    post = get_object_or_404(Post, pk=post_pk)
    
    content = request.POST.get('content', '').strip()
    parent_pk = request.POST.get('parent_pk')
    reply_to_pk = request.POST.get('reply_to_pk')
    
    if not content:
        return JsonResponse({
            'success': False,
            'error': '评论内容不能为空。',
        }, status=400)
    
    try:
        parent = None
        reply_to = None
        
        if parent_pk:
            parent = get_object_or_404(Comment, pk=parent_pk, post=post)
        
        if reply_to_pk:
            reply_to = get_object_or_404(Comment, pk=reply_to_pk, post=post).author
        
        comment = Comment.objects.create(
            post=post,
            author=request.user,
            content=content,
            parent=parent,
            reply_to=reply_to,
        )
        
        # 更新帖子统计
        post.comment_count += 1
        post.last_comment_at = timezone.now()
        post.save()
        
        return JsonResponse({
            'success': True,
            'comment': {
                'id': comment.id,
                'content': comment.content,
                'author': comment.author.username,
                'author_avatar': comment.author.avatar.url if comment.author.avatar else None,
                'created_at': comment.created_at.isoformat(),
                'like_count': comment.like_count,
            },
            'message': '评论发布成功！',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def alert_list(request):
    """
    警报列表视图
    """
    # 筛选参数
    alert_type = request.GET.get('type', 'all')
    alert_level = request.GET.get('level', 'all')
    is_active = request.GET.get('active', 'true')
    
    alerts = Alert.objects.filter(is_public=True)
    
    if alert_type != 'all':
        alerts = alerts.filter(alert_type=alert_type)
    
    if alert_level != 'all':
        alerts = alerts.filter(alert_level=alert_level)
    
    if is_active == 'true':
        alerts = alerts.filter(is_active=True)
    elif is_active == 'false':
        alerts = alerts.filter(is_active=False)
    
    alerts = alerts.order_by('-is_active', '-created_at')
    
    # 分页
    paginator = Paginator(alerts, 20)
    page = request.GET.get('page')
    alerts_page = paginator.get_page(page)
    
    context = {
        'alerts': alerts_page,
        'alert_type': alert_type,
        'alert_level': alert_level,
        'is_active': is_active,
        'alert_types': Alert.ALERT_TYPE_CHOICES,
        'alert_levels': Alert.ALERT_LEVEL_CHOICES,
    }
    return render(request, 'community/alert_list.html', context)


@login_required
def alert_detail(request, alert_pk):
    """
    警报详情视图
    """
    alert = get_object_or_404(Alert, pk=alert_pk, is_public=True)
    
    # 增加浏览量
    alert.view_count += 1
    alert.save()
    
    # 获取相关警报
    related_alerts = Alert.objects.filter(
        plant__species=alert.plant.species,
        is_public=True
    ).exclude(pk=alert.pk).order_by('-created_at')[:5]
    
    context = {
        'alert': alert,
        'related_alerts': related_alerts,
    }
    return render(request, 'community/alert_detail.html', context)


@login_required
def alert_create(request):
    """
    创建警报视图
    """
    if request.method == 'POST':
        plant_pk = request.POST.get('plant')
        alert_type = request.POST.get('alert_type', 'other')
        alert_level = request.POST.get('alert_level', 'warning')
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        
        if not plant_pk or not title or not description:
            messages.error(request, '请填写所有必填字段。')
            return redirect('community:alert_create')
        
        try:
            plant = Plant.objects.get(pk=plant_pk, user=request.user)
        except Plant.DoesNotExist:
            messages.error(request, '植物不存在。')
            return redirect('community:alert_create')
        
        # 创建警报
        alert = Alert.objects.create(
            user=request.user,
            plant=plant,
            alert_type=alert_type,
            alert_level=alert_level,
            title=title,
            description=description,
            is_active=True,
            is_public=True,
        )
        
        # 关联传感器数据
        sensor_data_pk = request.POST.get('sensor_data')
        if sensor_data_pk:
            from sensors.models import SensorData
            try:
                sensor_data = SensorData.objects.get(pk=sensor_data_pk, plant=plant)
                alert.sensor_data = sensor_data
                alert.save()
            except SensorData.DoesNotExist:
                pass
        
        # 调用AI诊断
        try:
            from plant_clinic.services import DiagnosisService
            diagnosis_service = DiagnosisService()
            diagnosis = diagnosis_service.diagnose_from_alert(alert)
            if diagnosis:
                alert.ai_diagnosis = diagnosis.diagnosis
                alert.ai_recommendations = diagnosis.recommendations
                alert.save()
        except:
            pass
        
        messages.success(request, '警报创建成功！已生成AI诊断建议。')
        return redirect('community:alert_detail', alert_pk=alert.pk)
    
    # 获取用户的植物
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    context = {
        'user_plants': user_plants,
        'alert_types': Alert.ALERT_TYPE_CHOICES,
        'alert_levels': Alert.ALERT_LEVEL_CHOICES,
    }
    return render(request, 'community/alert_form.html', context)


@login_required
@require_POST
def alert_resolve(request, alert_pk):
    """
    解决警报（API端点）
    """
    alert = get_object_or_404(Alert, pk=alert_pk, user=request.user)
    
    try:
        notes = request.POST.get('notes', '')
        alert.mark_as_resolved(notes)
        
        return JsonResponse({
            'success': True,
            'message': '警报已标记为已解决。',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def my_posts(request):
    """
    我的帖子视图
    """
    posts = Post.objects.filter(
        author=request.user
    ).order_by('-created_at')
    
    # 分页
    paginator = Paginator(posts, 20)
    page = request.GET.get('page')
    posts_page = paginator.get_page(page)
    
    context = {
        'posts': posts_page,
    }
    return render(request, 'community/my_posts.html', context)


@login_required
def my_alerts(request):
    """
    我的警报视图
    """
    alerts = Alert.objects.filter(
        user=request.user
    ).order_by('-is_active', '-created_at')
    
    # 分页
    paginator = Paginator(alerts, 20)
    page = request.GET.get('page')
    alerts_page = paginator.get_page(page)
    
    context = {
        'alerts': alerts_page,
    }
    return render(request, 'community/my_alerts.html', context)


@login_required
def my_bookmarks(request):
    """
    我的收藏视图
    """
    bookmarks = Bookmark.objects.filter(
        user=request.user
    ).order_by('-created_at')
    
    # 分页
    paginator = Paginator(bookmarks, 20)
    page = request.GET.get('page')
    bookmarks_page = paginator.get_page(page)
    
    context = {
        'bookmarks': bookmarks_page,
    }
    return render(request, 'community/my_bookmarks.html', context)


@login_required
def notifications(request):
    """
    通知列表视图
    """
    # 标记所有未读通知为已读
    Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).update(is_read=True, read_at=timezone.now())
    
    # 获取通知
    notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by('-created_at')
    
    # 分页
    paginator = Paginator(notifications, 30)
    page = request.GET.get('page')
    notifications_page = paginator.get_page(page)
    
    context = {
        'notifications': notifications_page,
    }
    return render(request, 'community/notifications.html', context)


@login_required
def get_unread_notifications_count(request):
    """
    获取未读通知数量（API端点）
    """
    count = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).count()
    
    return JsonResponse({
        'success': True,
        'count': count,
    })


@login_required
def tag_posts(request, tag_name):
    """
    标签帖子列表视图
    """
    tag = get_object_or_404(Tag, name=tag_name)
    
    posts = Post.objects.filter(
        tags=tag,
        status='published'
    ).order_by('-created_at')
    
    # 分页
    paginator = Paginator(posts, 20)
    page = request.GET.get('page')
    posts_page = paginator.get_page(page)
    
    context = {
        'tag': tag,
        'posts': posts_page,
    }
    return render(request, 'community/tag_posts.html', context)


@login_required
def search(request):
    """
    搜索视图
    """
    query = request.GET.get('q', '').strip()
    search_type = request.GET.get('type', 'posts')
    
    results = []
    
    if query:
        if search_type == 'posts':
            results = Post.objects.filter(
                Q(title__icontains=query) |
                Q(content__icontains=query) |
                Q(tags__name__icontains=query),
                status='published'
            ).distinct()
        elif search_type == 'alerts':
            results = Alert.objects.filter(
                Q(title__icontains=query) |
                Q(description__icontains=query),
                is_public=True
            )
        
        # 分页
        paginator = Paginator(results, 20)
        page = request.GET.get('page')
        results_page = paginator.get_page(page)
    else:
        results_page = None
    
    context = {
        'query': query,
        'search_type': search_type,
        'results': results_page,
    }
    return render(request, 'community/search.html', context)
