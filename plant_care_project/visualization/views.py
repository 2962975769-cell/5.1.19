from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from datetime import datetime, timedelta

from .services import visualization_service
from plants.models import Plant
from sensors.models import SensorData
from ai_module.models import HealthPrediction


@login_required
def dashboard(request):
    """
    数据可视化仪表盘视图
    """
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    # 获取仪表盘汇总数据
    dashboard_data = visualization_service.get_dashboard_summary_data(user_plants)
    
    # 获取最近的异常
    from ai_module.models import AnomalyDetection
    recent_anomalies = AnomalyDetection.objects.filter(
        plant__user=request.user,
        is_resolved=False
    ).order_by('-created_at')[:5]
    
    # 获取最近的传感器警报
    from sensors.models import SensorAlert
    recent_alerts = SensorAlert.objects.filter(
        sensor_device__user=request.user,
        is_active=True
    ).order_by('-created_at')[:5]
    
    context = {
        'user_plants': user_plants,
        'dashboard_data': dashboard_data,
        'recent_anomalies': recent_anomalies,
        'recent_alerts': recent_alerts,
    }
    return render(request, 'visualization/dashboard.html', context)


@login_required
def plant_visualization(request, plant_pk):
    """
    植物数据可视化视图
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    # 获取时间范围参数
    hours_back = int(request.GET.get('hours', 24))
    days_back = int(request.GET.get('days', 30))
    months_back = int(request.GET.get('months', 12))
    
    # 限制范围
    hours_back = max(1, min(168, hours_back))  # 1小时到7天
    days_back = max(1, min(90, days_back))      # 1天到3个月
    months_back = max(1, min(24, months_back))  # 1个月到2年
    
    context = {
        'plant': plant,
        'hours_back': hours_back,
        'days_back': days_back,
        'months_back': months_back,
    }
    return render(request, 'visualization/plant_visualization.html', context)


@login_required
def get_environment_chart_data_api(request, plant_pk):
    """
    获取环境参数图表数据（API端点）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    hours_back = int(request.GET.get('hours', 24))
    hours_back = max(1, min(168, hours_back))
    
    try:
        chart_data = visualization_service.get_environment_chart_data(plant, hours_back)
        return JsonResponse({
            'success': True,
            'data': chart_data,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def get_health_trend_chart_data_api(request, plant_pk):
    """
    获取健康趋势图表数据（API端点）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    days_back = int(request.GET.get('days', 30))
    days_back = max(1, min(90, days_back))
    
    try:
        chart_data = visualization_service.get_health_trend_chart_data(plant, days_back)
        return JsonResponse({
            'success': True,
            'data': chart_data,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def get_growth_chart_data_api(request, plant_pk):
    """
    获取生长图表数据（API端点）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    months_back = int(request.GET.get('months', 12))
    months_back = max(1, min(24, months_back))
    
    try:
        chart_data = visualization_service.get_growth_chart_data(plant, months_back)
        return JsonResponse({
            'success': True,
            'data': chart_data,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def get_comparison_chart_data_api(request):
    """
    获取植物对比图表数据（API端点）
    """
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    metric = request.GET.get('metric', 'health_score')
    
    try:
        chart_data = visualization_service.get_comparison_chart_data(user_plants, metric)
        return JsonResponse({
            'success': True,
            'data': chart_data,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def comparison_view(request):
    """
    植物对比视图
    """
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    # 获取对比指标
    metric = request.GET.get('metric', 'health_score')
    
    context = {
        'user_plants': user_plants,
        'selected_metric': metric,
        'metrics': [
            ('health_score', '健康评分'),
            ('temperature_score', '温度评分'),
            ('humidity_score', '湿度评分'),
            ('growth_potential', '生长潜力'),
        ],
    }
    return render(request, 'visualization/comparison.html', context)


@login_required
def realtime_monitor(request, plant_pk):
    """
    实时监控视图
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    # 获取最近的传感器数据
    recent_data = SensorData.objects.filter(
        plant=plant
    ).order_by('-timestamp')[:50]
    
    # 获取最新的健康预测
    latest_prediction = HealthPrediction.objects.filter(
        plant=plant
    ).order_by('-created_at').first()
    
    # 获取活跃警报
    from sensors.models import SensorAlert
    active_alerts = SensorAlert.objects.filter(
        sensor_device__plant=plant,
        is_active=True
    ).order_by('-created_at')
    
    context = {
        'plant': plant,
        'recent_data': recent_data[:10],
        'latest_prediction': latest_prediction,
        'active_alerts': active_alerts,
    }
    return render(request, 'visualization/realtime_monitor.html', context)


@login_required
def get_realtime_data_api(request, plant_pk):
    """
    获取实时数据（API端点，用于轮询）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    try:
        # 获取最近的10个数据点
        recent_data = SensorData.objects.filter(
            plant=plant
        ).order_by('-timestamp')[:10]
        
        data_points = []
        for data in recent_data:
            data_points.append({
                'timestamp': data.timestamp.isoformat(),
                'temperature': float(data.temperature) if data.temperature else None,
                'humidity': float(data.humidity) if data.humidity else None,
                'light_intensity': float(data.light_intensity) if data.light_intensity else None,
                'soil_moisture': float(data.soil_moisture) if data.soil_moisture else None,
                'temperature_status': data.temperature_status,
                'humidity_status': data.humidity_status,
                'light_status': data.light_status,
                'soil_moisture_status': data.soil_moisture_status,
            })
        
        # 获取最新预测
        latest_prediction = HealthPrediction.objects.filter(
            plant=plant
        ).order_by('-created_at').first()
        
        prediction_data = None
        if latest_prediction:
            prediction_data = {
                'health_score': float(latest_prediction.health_score),
                'health_status': latest_prediction.health_status,
                'confidence': float(latest_prediction.confidence),
                'temperature_score': float(latest_prediction.temperature_score),
                'humidity_score': float(latest_prediction.humidity_score),
                'light_score': float(latest_prediction.light_score),
                'soil_moisture_score': float(latest_prediction.soil_moisture_score),
                'growth_potential': float(latest_prediction.growth_potential),
                'stress_level': float(latest_prediction.stress_level),
                'disease_risk': float(latest_prediction.disease_risk),
                'pest_risk': float(latest_prediction.pest_risk),
            }
        
        # 获取活跃警报
        from sensors.models import SensorAlert
        active_alerts = SensorAlert.objects.filter(
            sensor_device__plant=plant,
            is_active=True
        ).order_by('-created_at')
        
        alerts_data = []
        for alert in active_alerts:
            alerts_data.append({
                'id': alert.id,
                'type': alert.get_alert_type_display(),
                'level': alert.get_alert_level_display(),
                'message': alert.message,
                'created_at': alert.created_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'data_points': data_points,
            'latest_prediction': prediction_data,
            'active_alerts': alerts_data,
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def export_chart_data(request, plant_pk):
    """
    导出图表数据（CSV）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    # 获取时间范围
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    # 准备查询
    query = SensorData.objects.filter(plant=plant)
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(timestamp__gte=timezone.make_aware(start_dt))
        except ValueError:
            pass
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(timestamp__lt=timezone.make_aware(end_dt))
        except ValueError:
            pass
    
    query = query.order_by('timestamp')
    
    # 生成CSV
    import csv
    from django.http import HttpResponse
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{plant.name}_sensor_data.csv"'
    
    writer = csv.writer(response)
    writer.writerow([
        '时间戳',
        '温度(°C)',
        '湿度(%)',
        '光照(lux)',
        '土壤湿度(%)',
        '土壤PH',
        '温度状态',
        '湿度状态',
        '光照状态',
        '土壤湿度状态',
    ])
    
    for data in query[:10000]:  # 限制10000条
        writer.writerow([
            data.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            data.temperature,
            data.humidity,
            data.light_intensity,
            data.soil_moisture,
            data.soil_ph,
            data.get_temperature_status_display(),
            data.get_humidity_status_display(),
            data.get_light_status_display(),
            data.get_soil_moisture_status_display(),
        ])
    
    return response
