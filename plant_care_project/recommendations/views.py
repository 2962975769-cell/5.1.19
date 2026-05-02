from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.db.models import Q, Count
from datetime import datetime, timedelta

from .models import (
    CareRecommendation, RecommendationRule, UserPreference,
    RecommendationFeedback, DailySummary
)
from .services import recommendation_generator
from plants.models import Plant


@login_required
def recommendations_home(request):
    """
    养护建议首页视图
    """
    user = request.user
    
    # 获取活跃的建议
    active_recommendations = CareRecommendation.objects.filter(
        user=user,
        is_active=True
    ).order_by('-priority', '-created_at')
    
    # 获取今日汇总
    today = timezone.now().date()
    today_summary = DailySummary.objects.filter(
        user=user,
        summary_date=today
    ).first()
    
    # 统计信息
    stats = {
        'total_active': active_recommendations.count(),
        'critical': active_recommendations.filter(priority='critical').count(),
        'high': active_recommendations.filter(priority='high').count(),
        'pending': active_recommendations.filter(status='pending').count(),
        'in_progress': active_recommendations.filter(status='in_progress').count(),
    }
    
    # 按类型分组
    type_groups = {}
    for rec in active_recommendations:
        rec_type = rec.recommendation_type
        if rec_type not in type_groups:
            type_groups[rec_type] = []
        type_groups[rec_type].append(rec)
    
    context = {
        'active_recommendations': active_recommendations[:10],
        'today_summary': today_summary,
        'stats': stats,
        'type_groups': type_groups,
    }
    return render(request, 'recommendations/home.html', context)


@login_required
def recommendations_list(request):
    """
    建议列表视图
    """
    user = request.user
    
    # 筛选参数
    status = request.GET.get('status', 'active')
    priority = request.GET.get('priority', 'all')
    rec_type = request.GET.get('type', 'all')
    
    # 基础查询
    if status == 'active':
        recommendations = CareRecommendation.objects.filter(
            user=user,
            is_active=True
        )
    elif status == 'all':
        recommendations = CareRecommendation.objects.filter(user=user)
    else:
        recommendations = CareRecommendation.objects.filter(
            user=user,
            status=status
        )
    
    # 优先级筛选
    if priority != 'all':
        recommendations = recommendations.filter(priority=priority)
    
    # 类型筛选
    if rec_type != 'all':
        recommendations = recommendations.filter(recommendation_type=rec_type)
    
    # 排序
    recommendations = recommendations.order_by('-priority', '-created_at')
    
    # 分页
    paginator = Paginator(recommendations, 20)
    page = request.GET.get('page')
    recommendations_page = paginator.get_page(page)
    
    context = {
        'recommendations': recommendations_page,
        'selected_status': status,
        'selected_priority': priority,
        'selected_type': rec_type,
        'statuses': [('active', '活跃'), ('all', '全部')] + list(CareRecommendation.STATUS_CHOICES),
        'priorities': [('all', '全部')] + list(CareRecommendation.PRIORITY_CHOICES),
        'types': [('all', '全部')] + list(CareRecommendation.RECOMMENDATION_TYPE_CHOICES),
    }
    return render(request, 'recommendations/list.html', context)


@login_required
def recommendation_detail(request, rec_pk):
    """
    建议详情视图
    """
    recommendation = get_object_or_404(
        CareRecommendation,
        pk=rec_pk,
        user=request.user
    )
    
    # 增加查看次数
    recommendation.increment_view_count()
    
    # 检查用户是否已反馈
    user_feedback = RecommendationFeedback.objects.filter(
        recommendation=recommendation,
        user=request.user
    ).first()
    
    # 获取相关建议
    related_recommendations = CareRecommendation.objects.filter(
        plant=recommendation.plant,
        is_active=True
    ).exclude(pk=recommendation.pk).order_by('-created_at')[:5]
    
    context = {
        'recommendation': recommendation,
        'user_feedback': user_feedback,
        'related_recommendations': related_recommendations,
    }
    return render(request, 'recommendations/detail.html', context)


@login_required
@require_POST
def recommendation_action(request, rec_pk):
    """
    建议操作（完成/忽略）（API端点）
    """
    recommendation = get_object_or_404(
        CareRecommendation,
        pk=rec_pk,
        user=request.user
    )
    
    try:
        action = request.POST.get('action')
        notes = request.POST.get('notes', '')
        
        if action == 'complete':
            recommendation.mark_as_completed(notes)
            message = '建议已标记为已完成！'
        elif action == 'dismiss':
            recommendation.mark_as_dismissed()
            message = '建议已忽略。'
        elif action == 'in_progress':
            recommendation.status = 'in_progress'
            recommendation.save()
            message = '建议状态已更新为处理中。'
        else:
            return JsonResponse({
                'success': False,
                'error': '无效的操作。',
            }, status=400)
        
        return JsonResponse({
            'success': True,
            'message': message,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def submit_feedback(request, rec_pk):
    """
    提交建议反馈（API端点）
    """
    recommendation = get_object_or_404(
        CareRecommendation,
        pk=rec_pk,
        user=request.user
    )
    
    # 检查是否已提交反馈
    existing = RecommendationFeedback.objects.filter(
        recommendation=recommendation,
        user=request.user
    ).first()
    
    if existing:
        return JsonResponse({
            'success': False,
            'error': '您已提交过反馈。',
        }, status=400)
    
    try:
        feedback_type = request.POST.get('feedback_type')
        rating = int(request.POST.get('rating', 3))
        comment = request.POST.get('comment', '')
        was_executed = request.POST.get('was_executed') == 'true'
        execution_result = request.POST.get('execution_result', '')
        
        feedback = RecommendationFeedback.objects.create(
            recommendation=recommendation,
            user=request.user,
            feedback_type=feedback_type,
            rating=rating,
            comment=comment,
            was_executed=was_executed,
            execution_result=execution_result,
        )
        
        return JsonResponse({
            'success': True,
            'message': '感谢您的反馈！',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def generate_recommendations(request, plant_pk=None):
    """
    生成养护建议（API端点）
    """
    user = request.user
    
    try:
        if plant_pk:
            # 为特定植物生成建议
            plant = get_object_or_404(Plant, pk=plant_pk, user=user)
            recommendations = recommendation_generator.generate_recommendations_for_plant(plant)
            
            return JsonResponse({
                'success': True,
                'plant': plant.name,
                'recommendations_count': len(recommendations),
                'recommendations': [
                    {
                        'id': rec.id,
                        'title': rec.title,
                        'type': rec.recommendation_type,
                        'priority': rec.priority,
                    }
                    for rec in recommendations
                ],
                'message': f'已为 {plant.name} 生成 {len(recommendations)} 条养护建议。',
            })
        else:
            # 为所有植物生成建议
            plants = Plant.objects.filter(user=user, is_active=True)
            total_recommendations = 0
            
            for plant in plants:
                recs = recommendation_generator.generate_recommendations_for_plant(plant)
                total_recommendations += len(recs)
            
            return JsonResponse({
                'success': True,
                'plants_count': plants.count(),
                'recommendations_count': total_recommendations,
                'message': f'已为 {plants.count()} 个植物生成 {total_recommendations} 条养护建议。',
            })
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def daily_summaries(request):
    """
    每日汇总列表视图
    """
    user = request.user
    
    summaries = DailySummary.objects.filter(
        user=user
    ).order_by('-summary_date')
    
    # 分页
    paginator = Paginator(summaries, 10)
    page = request.GET.get('page')
    summaries_page = paginator.get_page(page)
    
    context = {
        'summaries': summaries_page,
    }
    return render(request, 'recommendations/summaries.html', context)


@login_required
def daily_summary_detail(request, summary_pk):
    """
    每日汇总详情视图
    """
    summary = get_object_or_404(
        DailySummary,
        pk=summary_pk,
        user=request.user
    )
    
    # 获取相关建议
    recommendations = CareRecommendation.objects.filter(
        id__in=summary.recommendation_ids
    ).order_by('-priority', '-created_at')
    
    context = {
        'summary': summary,
        'recommendations': recommendations,
    }
    return render(request, 'recommendations/summary_detail.html', context)


@login_required
@require_POST
def mark_summary_read(request, summary_pk):
    """
    标记汇总为已读（API端点）
    """
    summary = get_object_or_404(
        DailySummary,
        pk=summary_pk,
        user=request.user
    )
    
    try:
        summary.is_read = True
        summary.read_at = timezone.now()
        summary.save()
        
        return JsonResponse({
            'success': True,
            'message': '汇总已标记为已读。',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def preferences(request):
    """
    用户偏好设置视图
    """
    user = request.user
    
    # 获取或创建用户偏好
    preference, created = UserPreference.objects.get_or_create(
        user=user,
        defaults={
            'notification_frequency': 'daily',
            'min_priority': 'medium',
            'watering_preference': 'flexible',
            'fertilizing_schedule': 'monthly',
            'experience_level': 'beginner',
            'enable_in_app': True,
        }
    )
    
    if request.method == 'POST':
        # 更新偏好
        preference.notification_frequency = request.POST.get('notification_frequency', 'daily')
        preference.min_priority = request.POST.get('min_priority', 'medium')
        preference.watering_preference = request.POST.get('watering_preference', 'flexible')
        preference.fertilizing_schedule = request.POST.get('fertilizing_schedule', 'monthly')
        preference.experience_level = request.POST.get('experience_level', 'beginner')
        preference.enable_in_app = request.POST.get('enable_in_app') == 'true'
        preference.enable_email = request.POST.get('enable_email') == 'true'
        preference.enable_sms = request.POST.get('enable_sms') == 'true'
        
        # 更新启用的建议类型
        enabled_types = request.POST.getlist('enabled_types')
        preference.enabled_recommendation_types = enabled_types
        
        preference.save()
        
        messages.success(request, '偏好设置已保存！')
        return redirect('recommendations:preferences')
    
    context = {
        'preference': preference,
        'notification_frequencies': UserPreference.NOTIFICATION_FREQUENCY_CHOICES,
        'priorities': CareRecommendation.PRIORITY_CHOICES,
        'watering_preferences': [
            ('morning', '早晨浇水'),
            ('evening', '傍晚浇水'),
            ('flexible', '灵活安排'),
        ],
        'fertilizing_schedules': [
            ('weekly', '每周'),
            ('biweekly', '每两周'),
            ('monthly', '每月'),
            ('seasonal', '按季节'),
        ],
        'experience_levels': [
            ('beginner', '新手'),
            ('intermediate', '有经验'),
            ('expert', '专家'),
        ],
        'recommendation_types': CareRecommendation.RECOMMENDATION_TYPE_CHOICES,
    }
    return render(request, 'recommendations/preferences.html', context)


@login_required
def rules_list(request):
    """
    建议规则列表视图
    """
    rules = RecommendationRule.objects.all().order_by('-is_active', '-created_at')
    
    context = {
        'rules': rules,
    }
    return render(request, 'recommendations/rules.html', context)


@login_required
def get_unread_count_api(request):
    """
    获取未读建议和汇总数量（API端点）
    """
    user = request.user
    
    try:
        # 活跃建议数量
        active_count = CareRecommendation.objects.filter(
            user=user,
            is_active=True
        ).count()
        
        # 未读汇总数量
        unread_summary_count = DailySummary.objects.filter(
            user=user,
            is_read=False
        ).count()
        
        # 待处理建议数量
        pending_count = CareRecommendation.objects.filter(
            user=user,
            is_active=True,
            status='pending'
        ).count()
        
        # 紧急建议数量
        critical_count = CareRecommendation.objects.filter(
            user=user,
            is_active=True,
            priority='critical'
        ).count()
        
        return JsonResponse({
            'success': True,
            'active_count': active_count,
            'unread_summary_count': unread_summary_count,
            'pending_count': pending_count,
            'critical_count': critical_count,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)
