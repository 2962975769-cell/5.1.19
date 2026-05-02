from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from datetime import datetime, timedelta
import json

from .models import SensorDevice, SensorData, SensorAlert
from .simulator import simulator


@login_required
def device_list(request):
    """
    传感器设备列表视图
    """
    devices = SensorDevice.objects.filter(user=request.user).order_by('-created_at')
    
    # 设备状态统计
    device_stats = {
        'total': devices.count(),
        'active': devices.filter(status='active').count(),
        'inactive': devices.filter(status='inactive').count(),
        'has_alert': devices.filter(alerts__is_active=True).distinct().count(),
    }
    
    context = {
        'devices': devices,
        'device_stats': device_stats,
    }
    return render(request, 'sensors/device_list.html', context)


@login_required
def device_detail(request, pk):
    """
    传感器设备详情视图
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    # 获取最近的传感器数据
    recent_data = SensorData.objects.filter(
        sensor_device=device
    ).order_by('-timestamp')[:100]
    
    # 获取活跃警报
    active_alerts = SensorAlert.objects.filter(
        sensor_device=device,
        is_active=True
    ).order_by('-created_at')
    
    # 获取最近24小时的统计数据
    end_time = timezone.now()
    start_time = end_time - timedelta(hours=24)
    
    data_24h = SensorData.objects.filter(
        sensor_device=device,
        timestamp__gte=start_time,
        timestamp__lte=end_time
    )
    
    stats_24h = {}
    if data_24h.exists():
        from django.db.models import Avg, Max, Min
        stats_24h = {
            'temperature_avg': data_24h.aggregate(Avg('temperature'))['temperature__avg'],
            'temperature_max': data_24h.aggregate(Max('temperature'))['temperature__max'],
            'temperature_min': data_24h.aggregate(Min('temperature'))['temperature__min'],
            'humidity_avg': data_24h.aggregate(Avg('humidity'))['humidity__avg'],
            'light_avg': data_24h.aggregate(Avg('light_intensity'))['light_intensity__avg'],
            'soil_moisture_avg': data_24h.aggregate(Avg('soil_moisture'))['soil_moisture__avg'],
            'data_count': data_24h.count(),
        }
    
    context = {
        'device': device,
        'recent_data': recent_data[:20],  # 只显示最近20条
        'active_alerts': active_alerts,
        'stats_24h': stats_24h,
    }
    return render(request, 'sensors/device_detail.html', context)


@login_required
def device_create(request):
    """
    创建传感器设备视图
    """
    if request.method == 'POST':
        device_name = request.POST.get('name', '新传感器设备')
        device_id = request.POST.get('device_id', f'SIM-{timezone.now().strftime("%Y%m%d%H%M%S")}')
        
        device = SensorDevice.objects.create(
            user=request.user,
            name=device_name,
            device_id=device_id,
            description=request.POST.get('description', ''),
            is_simulated=True,
        )
        
        messages.success(request, f'传感器设备 "{device.name}" 创建成功！')
        return redirect('sensors:device_detail', pk=device.pk)
    
    context = {}
    return render(request, 'sensors/device_form.html', context)


@login_required
def device_edit(request, pk):
    """
    编辑传感器设备视图
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    if request.method == 'POST':
        device.name = request.POST.get('name', device.name)
        device.description = request.POST.get('description', device.description)
        device.sampling_interval = int(request.POST.get('sampling_interval', device.sampling_interval))
        device.save()
        
        messages.success(request, f'传感器设备 "{device.name}" 更新成功！')
        return redirect('sensors:device_detail', pk=device.pk)
    
    context = {
        'device': device,
    }
    return render(request, 'sensors/device_form.html', context)


@login_required
def device_delete(request, pk):
    """
    删除传感器设备视图
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    if request.method == 'POST':
        device_name = device.name
        device.unbind_plant()
        device.delete()
        messages.success(request, f'传感器设备 "{device_name}" 已删除。')
        return redirect('sensors:device_list')
    
    context = {
        'device': device,
    }
    return render(request, 'sensors/device_confirm_delete.html', context)


@login_required
def device_bind_plant(request, pk):
    """
    绑定设备到植物视图
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    if request.method == 'POST':
        plant_pk = request.POST.get('plant_pk')
        if plant_pk:
            from plants.models import Plant
            try:
                plant = Plant.objects.get(pk=plant_pk, user=request.user)
                device.bind_plant(plant)
                messages.success(request, f'设备已绑定到植物 "{plant.name}"。')
            except Plant.DoesNotExist:
                messages.error(request, '植物不存在。')
        else:
            device.unbind_plant()
            messages.success(request, '设备已解绑。')
        
        return redirect('sensors:device_detail', pk=device.pk)
    
    # 获取用户的植物列表
    from plants.models import Plant
    plants = Plant.objects.filter(user=request.user, is_active=True)
    
    context = {
        'device': device,
        'plants': plants,
    }
    return render(request, 'sensors/device_bind_plant.html', context)


@login_required
@require_POST
def generate_simulated_data(request, pk):
    """
    生成模拟传感器数据（API端点）
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    try:
        sensor_data = simulator.generate_realtime_data(device)
        
        # 检查是否需要生成警报
        alerts = simulator.check_for_alerts(sensor_data)
        for alert in alerts:
            alert.save()
        
        return JsonResponse({
            'success': True,
            'data': {
                'timestamp': sensor_data.timestamp.isoformat(),
                'temperature': sensor_data.temperature,
                'humidity': sensor_data.humidity,
                'light_intensity': sensor_data.light_intensity,
                'soil_moisture': sensor_data.soil_moisture,
            },
            'alerts_count': len(alerts),
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def generate_historical_data(request, pk):
    """
    生成历史模拟数据（API端点）
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    try:
        days = int(request.POST.get('days', 7))
        interval_minutes = int(request.POST.get('interval_minutes', 60))
        
        end_time = timezone.now()
        start_time = end_time - timedelta(days=days)
        
        count = simulator.save_historical_data(
            device=device,
            start_time=start_time,
            end_time=end_time,
            interval_minutes=interval_minutes,
            introduce_anomalies=True
        )
        
        return JsonResponse({
            'success': True,
            'message': f'成功生成 {count} 条历史数据',
            'count': count,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def sensor_data_list(request, pk):
    """
    传感器数据列表视图（带分页）
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    # 获取筛选参数
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    status = request.GET.get('status')
    
    data_qs = SensorData.objects.filter(sensor_device=device)
    
    # 日期筛选
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            data_qs = data_qs.filter(timestamp__gte=timezone.make_aware(start_dt))
        except ValueError:
            pass
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            data_qs = data_qs.filter(timestamp__lt=timezone.make_aware(end_dt))
        except ValueError:
            pass
    
    # 状态筛选
    if status and status != 'all':
        status_filters = {
            'abnormal': models.Q(temperature_status__ne='normal') | 
                        models.Q(humidity_status__ne='normal') |
                        models.Q(light_status__ne='normal') |
                        models.Q(soil_moisture_status__ne='normal'),
        }
        from django.db import models
        if status in status_filters:
            data_qs = data_qs.filter(status_filters[status])
    
    data_qs = data_qs.order_by('-timestamp')
    
    # 分页
    paginator = Paginator(data_qs, 50)
    page = request.GET.get('page')
    data_list = paginator.get_page(page)
    
    context = {
        'device': device,
        'data_list': data_list,
        'start_date': start_date,
        'end_date': end_date,
        'selected_status': status,
    }
    return render(request, 'sensors/sensor_data_list.html', context)


@login_required
def alert_list(request):
    """
    警报列表视图
    """
    # 获取用户所有设备的警报
    devices = SensorDevice.objects.filter(user=request.user)
    alerts = SensorAlert.objects.filter(sensor_device__in=devices)
    
    # 筛选参数
    alert_level = request.GET.get('alert_level')
    alert_type = request.GET.get('alert_type')
    is_active = request.GET.get('is_active')
    
    if alert_level:
        alerts = alerts.filter(alert_level=alert_level)
    
    if alert_type:
        alerts = alerts.filter(alert_type=alert_type)
    
    if is_active is not None and is_active != '':
        alerts = alerts.filter(is_active=is_active == 'true')
    
    alerts = alerts.order_by('-created_at')
    
    # 分页
    paginator = Paginator(alerts, 30)
    page = request.GET.get('page')
    alerts_list = paginator.get_page(page)
    
    context = {
        'alerts_list': alerts_list,
        'alert_levels': SensorAlert.ALERT_LEVEL_CHOICES,
        'alert_types': SensorAlert.ALERT_TYPE_CHOICES,
        'selected_level': alert_level,
        'selected_type': alert_type,
        'selected_active': is_active,
    }
    return render(request, 'sensors/alert_list.html', context)


@login_required
@require_POST
def acknowledge_alert(request, pk):
    """
    确认警报（API端点）
    """
    devices = SensorDevice.objects.filter(user=request.user)
    alert = get_object_or_404(SensorAlert, pk=pk, sensor_device__in=devices)
    
    alert.acknowledge(request.user)
    
    return JsonResponse({
        'success': True,
        'message': '警报已确认',
    })


@login_required
def get_realtime_data_api(request, pk):
    """
    获取实时数据API（用于前端轮询）
    """
    device = get_object_or_404(SensorDevice, pk=pk, user=request.user)
    
    # 获取最近10条数据
    recent_data = SensorData.objects.filter(
        sensor_device=device
    ).order_by('-timestamp')[:10]
    
    data_list = []
    for data in recent_data:
        data_list.append({
            'timestamp': data.timestamp.isoformat(),
            'temperature': data.temperature,
            'humidity': data.humidity,
            'light_intensity': data.light_intensity,
            'soil_moisture': data.soil_moisture,
            'soil_ph': data.soil_ph,
            'temperature_status': data.temperature_status,
            'humidity_status': data.humidity_status,
            'light_status': data.light_status,
            'soil_moisture_status': data.soil_moisture_status,
        })
    
    return JsonResponse({
        'success': True,
        'data': data_list,
    })
