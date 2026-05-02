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
    Diagnosis, Disease, Symptom, TreatmentPlan,
    ExpertProfile, DiagnosisComment, DiagnosisFeedback
)
from .services import diagnosis_service
from plants.models import Plant
from sensors.models import SensorData


@login_required
def clinic_home(request):
    """
    植物诊所首页视图
    """
    # 获取热门病害
    hot_diseases = Disease.objects.order_by('-diagnosis_count')[:10]
    
    # 获取常见症状
    common_symptoms = Symptom.objects.all()[:20]
    
    # 获取用户的诊断历史
    user_diagnoses = Diagnosis.objects.filter(
        user=request.user
    ).order_by('-diagnosed_at')[:10]
    
    # 获取待解决的诊断
    pending_diagnoses = Diagnosis.objects.filter(
        user=request.user,
        status='pending'
    ).count()
    
    # 获取专家列表
    experts = ExpertProfile.objects.filter(
        is_verified=True,
        is_available=True
    ).order_by('-rating')[:10]
    
    context = {
        'hot_diseases': hot_diseases,
        'common_symptoms': common_symptoms,
        'user_diagnoses': user_diagnoses,
        'pending_diagnoses': pending_diagnoses,
        'experts': experts,
    }
    return render(request, 'plant_clinic/home.html', context)


@login_required
def diagnosis_create(request):
    """
    创建诊断视图
    """
    if request.method == 'POST':
        plant_pk = request.POST.get('plant')
        symptoms_input = request.POST.get('symptoms', '')
        symptoms_description = request.POST.get('symptoms_description', '')
        
        if not plant_pk:
            messages.error(request, '请选择要诊断的植物。')
            return redirect('plant_clinic:diagnosis_create')
        
        try:
            plant = Plant.objects.get(pk=plant_pk, user=request.user)
        except Plant.DoesNotExist:
            messages.error(request, '植物不存在。')
            return redirect('plant_clinic:diagnosis_create')
        
        # 解析症状
        symptoms = [s.strip() for s in symptoms_input.split(',') if s.strip()]
        if not symptoms and not symptoms_description:
            messages.error(request, '请描述植物的症状。')
            return redirect('plant_clinic:diagnosis_create')
        
        # 准备环境数据
        environment_data = {}
        
        # 获取最近的传感器数据
        latest_sensor_data = SensorData.objects.filter(
            plant=plant
        ).order_by('-timestamp').first()
        
        if latest_sensor_data:
            environment_data = {
                'temperature': latest_sensor_data.temperature,
                'humidity': latest_sensor_data.humidity,
                'light_intensity': latest_sensor_data.light_intensity,
                'soil_moisture': latest_sensor_data.soil_moisture,
                'temperature_status': latest_sensor_data.temperature_status,
                'humidity_status': latest_sensor_data.humidity_status,
                'light_status': latest_sensor_data.light_status,
                'soil_moisture_status': latest_sensor_data.soil_moisture_status,
            }
        
        # 处理图片
        images = []
        if 'images' in request.FILES:
            # 这里简化处理，实际项目中应该保存图片
            for img in request.FILES.getlist('images'):
                images.append({
                    'name': img.name,
                    'size': img.size,
                })
        
        # 调用诊断服务
        try:
            diagnosis = diagnosis_service.diagnose_from_symptoms(
                plant=plant,
                symptoms=symptoms if symptoms else [symptoms_description[:100]],
                environment_data=environment_data,
                images=images,
            )
            
            # 关联传感器数据
            if latest_sensor_data:
                diagnosis.sensor_data = latest_sensor_data
                diagnosis.save()
            
            messages.success(request, 'AI诊断完成！请查看诊断结果。')
            return redirect('plant_clinic:diagnosis_detail', diagnosis_pk=diagnosis.pk)
            
        except Exception as e:
            messages.error(request, f'诊断失败：{str(e)}')
            return redirect('plant_clinic:diagnosis_create')
    
    # 获取用户的植物
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    # 获取症状列表
    symptoms = Symptom.objects.all()
    
    # 获取病害列表（用于参考）
    diseases = Disease.objects.all()[:50]
    
    context = {
        'user_plants': user_plants,
        'symptoms': symptoms,
        'diseases': diseases,
    }
    return render(request, 'plant_clinic/diagnosis_form.html', context)


@login_required
def diagnosis_detail(request, diagnosis_pk):
    """
    诊断详情视图
    """
    diagnosis = get_object_or_404(Diagnosis, pk=diagnosis_pk, user=request.user)
    
    # 获取评论
    comments = DiagnosisComment.objects.filter(
        diagnosis=diagnosis
    ).order_by('-created_at')
    
    # 获取治疗方案
    treatment_plans = TreatmentPlan.objects.filter(
        diagnosis=diagnosis
    ).order_by('-created_at')
    
    # 检查用户是否已反馈
    user_feedback = DiagnosisFeedback.objects.filter(
        diagnosis=diagnosis,
        user=request.user
    ).first()
    
    context = {
        'diagnosis': diagnosis,
        'comments': comments,
        'treatment_plans': treatment_plans,
        'user_feedback': user_feedback,
    }
    return render(request, 'plant_clinic/diagnosis_detail.html', context)


@login_required
def diagnosis_history(request):
    """
    诊断历史视图
    """
    # 筛选参数
    status = request.GET.get('status', 'all')
    diagnosis_type = request.GET.get('type', 'all')
    
    diagnoses = Diagnosis.objects.filter(
        user=request.user
    ).order_by('-diagnosed_at')
    
    # 筛选
    if status != 'all':
        diagnoses = diagnoses.filter(status=status)
    
    if diagnosis_type != 'all':
        diagnoses = diagnoses.filter(diagnosis_type=diagnosis_type)
    
    # 分页
    paginator = Paginator(diagnoses, 20)
    page = request.GET.get('page')
    diagnoses_page = paginator.get_page(page)
    
    context = {
        'diagnoses': diagnoses_page,
        'selected_status': status,
        'selected_type': diagnosis_type,
        'statuses': Diagnosis.DIAGNOSIS_STATUS_CHOICES,
        'types': Diagnosis.DIAGNOSIS_TYPE_CHOICES,
    }
    return render(request, 'plant_clinic/diagnosis_history.html', context)


@login_required
@require_POST
def diagnosis_confirm(request, diagnosis_pk):
    """
    确认诊断（API端点）
    """
    diagnosis = get_object_or_404(Diagnosis, pk=diagnosis_pk, user=request.user)
    
    try:
        diagnosis.confirm()
        
        return JsonResponse({
            'success': True,
            'message': '诊断已确认！',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def diagnosis_resolve(request, diagnosis_pk):
    """
    标记诊断为已解决（API端点）
    """
    diagnosis = get_object_or_404(Diagnosis, pk=diagnosis_pk, user=request.user)
    
    try:
        diagnosis.resolve()
        
        return JsonResponse({
            'success': True,
            'message': '诊断已标记为已解决！',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def comment_create(request, diagnosis_pk):
    """
    创建诊断评论（API端点）
    """
    diagnosis = get_object_or_404(Diagnosis, pk=diagnosis_pk)
    
    content = request.POST.get('content', '').strip()
    
    if not content:
        return JsonResponse({
            'success': False,
            'error': '评论内容不能为空。',
        }, status=400)
    
    try:
        # 检查是否为专家评论
        is_expert = ExpertProfile.objects.filter(
            user=request.user,
            is_verified=True
        ).exists()
        
        comment = DiagnosisComment.objects.create(
            diagnosis=diagnosis,
            user=request.user,
            content=content,
            is_expert_comment=is_expert,
        )
        
        # 更新诊断评论计数
        diagnosis.comment_count += 1
        diagnosis.save()
        
        return JsonResponse({
            'success': True,
            'comment': {
                'id': comment.id,
                'content': comment.content,
                'user': comment.user.username,
                'is_expert': comment.is_expert_comment,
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
@require_POST
def submit_feedback(request, diagnosis_pk):
    """
    提交诊断反馈（API端点）
    """
    diagnosis = get_object_or_404(Diagnosis, pk=diagnosis_pk, user=request.user)
    
    # 检查是否已提交反馈
    existing_feedback = DiagnosisFeedback.objects.filter(
        diagnosis=diagnosis,
        user=request.user
    ).first()
    
    if existing_feedback:
        return JsonResponse({
            'success': False,
            'error': '您已提交过反馈。',
        }, status=400)
    
    try:
        is_helpful = request.POST.get('is_helpful') == 'true'
        rating = int(request.POST.get('rating', 0))
        comment = request.POST.get('comment', '')
        actual_outcome = request.POST.get('actual_outcome', '')
        
        feedback = DiagnosisFeedback.objects.create(
            diagnosis=diagnosis,
            user=request.user,
            is_helpful=is_helpful,
            rating=rating,
            comment=comment,
            actual_outcome=actual_outcome,
        )
        
        # 更新诊断帮助计数
        if is_helpful:
            diagnosis.helpful_count += 1
            diagnosis.save()
        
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
def treatment_plan_create(request, diagnosis_pk):
    """
    创建治疗方案视图
    """
    diagnosis = get_object_or_404(Diagnosis, pk=diagnosis_pk, user=request.user)
    
    if request.method == 'POST':
        try:
            # 调用服务生成治疗方案
            treatment_plan = diagnosis_service.generate_treatment_plan(diagnosis)
            
            messages.success(request, '治疗方案已生成！')
            return redirect('plant_clinic:treatment_plan_detail', plan_pk=treatment_plan.pk)
            
        except Exception as e:
            messages.error(request, f'生成治疗方案失败：{str(e)}')
            return redirect('plant_clinic:diagnosis_detail', diagnosis_pk=diagnosis.pk)
    
    context = {
        'diagnosis': diagnosis,
    }
    return render(request, 'plant_clinic/treatment_plan_form.html', context)


@login_required
def treatment_plan_detail(request, plan_pk):
    """
    治疗方案详情视图
    """
    treatment_plan = get_object_or_404(
        TreatmentPlan, 
        pk=plan_pk, 
        user=request.user
    )
    
    context = {
        'treatment_plan': treatment_plan,
    }
    return render(request, 'plant_clinic/treatment_plan_detail.html', context)


@login_required
@require_POST
def treatment_plan_update_status(request, plan_pk):
    """
    更新治疗方案状态（API端点）
    """
    treatment_plan = get_object_or_404(
        TreatmentPlan, 
        pk=plan_pk, 
        user=request.user
    )
    
    try:
        new_status = request.POST.get('status')
        
        if new_status in [choice[0] for choice in TreatmentPlan.TREATMENT_STATUS_CHOICES]:
            treatment_plan.status = new_status
            
            if new_status == 'completed':
                treatment_plan.actual_end_date = timezone.now().date()
            
            treatment_plan.save()
            
            return JsonResponse({
                'success': True,
                'message': '状态更新成功！',
            })
        
        return JsonResponse({
            'success': False,
            'error': '无效的状态值。',
        }, status=400)
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def disease_list(request):
    """
    病害列表视图
    """
    # 筛选参数
    disease_type = request.GET.get('type', 'all')
    search_query = request.GET.get('search', '')
    
    diseases = Disease.objects.all()
    
    # 筛选类型
    if disease_type != 'all':
        diseases = diseases.filter(disease_type=disease_type)
    
    # 搜索
    if search_query:
        diseases = diseases.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(symptoms_description__icontains=search_query)
        )
    
    diseases = diseases.order_by('-diagnosis_count', 'name')
    
    # 分页
    paginator = Paginator(diseases, 20)
    page = request.GET.get('page')
    diseases_page = paginator.get_page(page)
    
    context = {
        'diseases': diseases_page,
        'selected_type': disease_type,
        'search_query': search_query,
        'disease_types': Disease.DISEASE_TYPE_CHOICES,
    }
    return render(request, 'plant_clinic/disease_list.html', context)


@login_required
def disease_detail(request, disease_pk):
    """
    病害详情视图
    """
    disease = get_object_or_404(Disease, pk=disease_pk)
    
    # 获取相关诊断
    related_diagnoses = Diagnosis.objects.filter(
        primary_disease=disease
    ).order_by('-diagnosed_at')[:10]
    
    # 获取相关症状
    related_symptoms = disease.symptoms.all()
    
    context = {
        'disease': disease,
        'related_diagnoses': related_diagnoses,
        'related_symptoms': related_symptoms,
    }
    return render(request, 'plant_clinic/disease_detail.html', context)


@login_required
def expert_list(request):
    """
    专家列表视图
    """
    # 筛选参数
    category = request.GET.get('category', 'all')
    
    experts = ExpertProfile.objects.filter(
        is_verified=True
    ).order_by('-rating', '-diagnosis_count')
    
    # 筛选类别
    if category != 'all':
        experts = experts.filter(category=category)
    
    # 分页
    paginator = Paginator(experts, 10)
    page = request.GET.get('page')
    experts_page = paginator.get_page(page)
    
    context = {
        'experts': experts_page,
        'selected_category': category,
        'categories': ExpertProfile.EXPERT_CATEGORY_CHOICES,
    }
    return render(request, 'plant_clinic/expert_list.html', context)


@login_required
def expert_detail(request, expert_pk):
    """
    专家详情视图
    """
    expert = get_object_or_404(ExpertProfile, pk=expert_pk, is_verified=True)
    
    # 获取专家的诊断
    expert_diagnoses = Diagnosis.objects.filter(
        expert=expert.user
    ).order_by('-diagnosed_at')[:20]
    
    context = {
        'expert': expert,
        'expert_diagnoses': expert_diagnoses,
    }
    return render(request, 'plant_clinic/expert_detail.html', context)


@login_required
def quick_diagnosis_api(request):
    """
    快速诊断API端点
    """
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': '仅支持POST请求。',
        }, status=405)
    
    try:
        plant_pk = request.POST.get('plant')
        symptoms = request.POST.getlist('symptoms', [])
        symptoms_text = request.POST.get('symptoms_text', '')
        
        if not plant_pk:
            return JsonResponse({
                'success': False,
                'error': '请选择植物。',
            }, status=400)
        
        plant = Plant.objects.get(pk=plant_pk, user=request.user)
        
        # 合并症状
        all_symptoms = symptoms
        if symptoms_text:
            all_symptoms.append(symptoms_text)
        
        if not all_symptoms:
            return JsonResponse({
                'success': False,
                'error': '请提供症状描述。',
            }, status=400)
        
        # 获取环境数据
        environment_data = {}
        latest_sensor_data = SensorData.objects.filter(
            plant=plant
        ).order_by('-timestamp').first()
        
        if latest_sensor_data:
            environment_data = {
                'temperature': latest_sensor_data.temperature,
                'humidity': latest_sensor_data.humidity,
                'light_intensity': latest_sensor_data.light_intensity,
                'soil_moisture': latest_sensor_data.soil_moisture,
            }
        
        # 调用诊断服务
        diagnosis = diagnosis_service.diagnose_from_symptoms(
            plant=plant,
            symptoms=all_symptoms,
            environment_data=environment_data,
        )
        
        return JsonResponse({
            'success': True,
            'diagnosis': {
                'id': diagnosis.id,
                'primary_disease': diagnosis.primary_disease.name if diagnosis.primary_disease else None,
                'diagnosis': diagnosis.diagnosis,
                'recommendations': diagnosis.recommendations,
                'severity': diagnosis.get_severity_display(),
                'ai_confidence': diagnosis.ai_confidence,
                'ai_possible_diseases': diagnosis.ai_possible_diseases,
            },
        })
        
    except Plant.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': '植物不存在。',
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)
