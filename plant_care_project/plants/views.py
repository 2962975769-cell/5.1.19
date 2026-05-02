from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.http import JsonResponse
from django.utils import timezone

from .models import Plant, PlantSpecies, CareLog, GrowthRecord
from .forms import PlantForm, PlantSpeciesForm, CareLogForm, GrowthRecordForm


def plant_species_list(request):
    """
    植物品种列表视图
    """
    species_list = PlantSpecies.objects.all().order_by('name')
    
    # 按类别筛选
    category = request.GET.get('category')
    if category:
        species_list = species_list.filter(category=category)
    
    # 搜索功能
    search_query = request.GET.get('search')
    if search_query:
        species_list = species_list.filter(
            models.Q(name__icontains=search_query) |
            models.Q(scientific_name__icontains=search_query) |
            models.Q(description__icontains=search_query)
        )
    
    from django.db import models
    
    categories = PlantSpecies.objects.values_list('category', flat=True).distinct()
    
    context = {
        'species_list': species_list,
        'categories': categories,
        'selected_category': category,
        'search_query': search_query,
    }
    return render(request, 'plants/species_list.html', context)


def plant_species_detail(request, pk):
    """
    植物品种详情视图
    """
    species = get_object_or_404(PlantSpecies, pk=pk)
    
    context = {
        'species': species,
    }
    return render(request, 'plants/species_detail.html', context)


@login_required
def plant_list(request):
    """
    用户植物列表视图
    """
    plants = Plant.objects.filter(user=request.user, is_active=True).order_by('-created_at')
    
    # 按健康状态筛选
    health_status = request.GET.get('health_status')
    if health_status:
        plants = plants.filter(health_status=health_status)
    
    # 搜索功能
    search_query = request.GET.get('search')
    if search_query:
        plants = plants.filter(
            models.Q(name__icontains=search_query) |
            models.Q(nickname__icontains=search_query) |
            models.Q(description__icontains=search_query)
        )
    
    from django.db import models
    
    health_statuses = Plant.HEALTH_STATUS_CHOICES
    
    context = {
        'plants': plants,
        'health_statuses': health_statuses,
        'selected_health_status': health_status,
        'search_query': search_query,
    }
    return render(request, 'plants/plant_list.html', context)


@login_required
def plant_detail(request, pk):
    """
    植物详情视图
    """
    plant = get_object_or_404(Plant, pk=pk, user=request.user)
    
    # 获取最近的养护日志
    recent_care_logs = CareLog.objects.filter(plant=plant).order_by('-created_at')[:10]
    
    # 获取生长记录
    growth_records = GrowthRecord.objects.filter(plant=plant).order_by('-record_date')[:10]
    
    # 获取传感器数据（如果有）
    sensor_data = []
    if plant.has_sensor:
        from sensors.models import SensorData
        sensor_data = SensorData.objects.filter(plant=plant).order_by('-timestamp')[:50]
    
    # 获取AI预测
    predictions = []
    try:
        from ai_module.models import HealthPrediction
        predictions = HealthPrediction.objects.filter(plant=plant).order_by('-prediction_date')[:5]
    except:
        pass
    
    context = {
        'plant': plant,
        'recent_care_logs': recent_care_logs,
        'growth_records': growth_records,
        'sensor_data': sensor_data,
        'predictions': predictions,
    }
    return render(request, 'plants/plant_detail.html', context)


@login_required
def plant_create(request):
    """
    创建植物档案视图
    """
    if request.method == 'POST':
        form = PlantForm(request.POST, request.FILES)
        if form.is_valid():
            plant = form.save(commit=False)
            plant.user = request.user
            plant.save()
            messages.success(request, f'植物 "{plant.name}" 创建成功！')
            return redirect('plants:plant_detail', pk=plant.pk)
        else:
            messages.error(request, '创建失败，请检查输入。')
    else:
        form = PlantForm()
    
    # 获取推荐的植物品种
    recommended_species = PlantSpecies.objects.all()[:5]
    
    context = {
        'form': form,
        'recommended_species': recommended_species,
    }
    return render(request, 'plants/plant_form.html', context)


@login_required
def plant_edit(request, pk):
    """
    编辑植物档案视图
    """
    plant = get_object_or_404(Plant, pk=pk, user=request.user)
    
    if request.method == 'POST':
        form = PlantForm(request.POST, request.FILES, instance=plant)
        if form.is_valid():
            form.save()
            messages.success(request, f'植物 "{plant.name}" 更新成功！')
            return redirect('plants:plant_detail', pk=plant.pk)
        else:
            messages.error(request, '更新失败，请检查输入。')
    else:
        form = PlantForm(instance=plant)
    
    context = {
        'form': form,
        'plant': plant,
        'is_edit': True,
    }
    return render(request, 'plants/plant_form.html', context)


@login_required
def plant_delete(request, pk):
    """
    删除植物档案视图
    """
    plant = get_object_or_404(Plant, pk=pk, user=request.user)
    
    if request.method == 'POST':
        plant.is_active = False
        plant.save()
        messages.success(request, f'植物 "{plant.name}" 已删除。')
        return redirect('plants:plant_list')
    
    context = {
        'plant': plant,
    }
    return render(request, 'plants/plant_confirm_delete.html', context)


@login_required
def care_log_create(request, plant_pk):
    """
    创建养护日志视图
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    if request.method == 'POST':
        form = CareLogForm(request.POST, request.FILES)
        if form.is_valid():
            care_log = form.save(commit=False)
            care_log.plant = plant
            care_log.user = request.user
            care_log.save()
            
            # 更新植物的最后养护时间
            if care_log.care_type == 'water':
                plant.last_watered = timezone.now()
            elif care_log.care_type == 'fertilize':
                plant.last_fertilized = timezone.now()
            elif care_log.care_type == 'repot':
                plant.last_repotted = timezone.now()
            plant.save()
            
            messages.success(request, '养护日志记录成功！')
            return redirect('plants:plant_detail', pk=plant.pk)
        else:
            messages.error(request, '记录失败，请检查输入。')
    else:
        form = CareLogForm()
    
    context = {
        'form': form,
        'plant': plant,
    }
    return render(request, 'plants/care_log_form.html', context)


@login_required
def growth_record_create(request, plant_pk):
    """
    创建生长记录视图
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    if request.method == 'POST':
        form = GrowthRecordForm(request.POST, request.FILES)
        if form.is_valid():
            growth_record = form.save(commit=False)
            growth_record.plant = plant
            growth_record.user = request.user
            growth_record.save()
            
            messages.success(request, '生长记录添加成功！')
            return redirect('plants:plant_detail', pk=plant.pk)
        else:
            messages.error(request, '添加失败，请检查输入。')
    else:
        form = GrowthRecordForm(initial={'record_date': timezone.now().date()})
    
    context = {
        'form': form,
        'plant': plant,
    }
    return render(request, 'plants/growth_record_form.html', context)


@login_required
def plant_dashboard(request, pk):
    """
    植物数据仪表盘视图
    """
    plant = get_object_or_404(Plant, pk=pk, user=request.user)
    
    # 获取可视化数据
    visualization_data = {}
    try:
        from visualization.services import VisualizationService
        viz_service = VisualizationService()
        visualization_data = {
            'environment_chart': viz_service.get_environment_chart_data(plant),
            'health_trend_chart': viz_service.get_health_trend_chart_data(plant),
            'growth_chart': viz_service.get_growth_chart_data(plant),
        }
    except:
        pass
    
    # 获取推荐
    recommendations = []
    try:
        from recommendations.models import CareRecommendation
        recommendations = CareRecommendation.objects.filter(
            plant=plant,
            is_active=True
        ).order_by('-created_at')[:5]
    except:
        pass
    
    context = {
        'plant': plant,
        'visualization_data': visualization_data,
        'recommendations': recommendations,
    }
    return render(request, 'plants/plant_dashboard.html', context)


@login_required
def plant_health_check(request, pk):
    """
    植物健康检查视图
    """
    plant = get_object_or_404(Plant, pk=pk, user=request.user)
    
    # 调用AI模型进行健康预测
    try:
        from ai_module.services import HealthPredictionService
        prediction_service = HealthPredictionService()
        prediction = prediction_service.predict_plant_health(plant)
        
        messages.success(request, f'健康检查完成！当前健康评分：{prediction.health_score:.1f}分')
    except Exception as e:
        messages.error(request, f'健康检查失败：{str(e)}')
    
    return redirect('plants:plant_detail', pk=plant.pk)
