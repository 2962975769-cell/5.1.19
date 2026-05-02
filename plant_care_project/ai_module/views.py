from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from datetime import datetime, timedelta

from .models import HealthPrediction, AnomalyDetection, GrowthForecast, ModelTrainingRecord
from .services import (
    health_prediction_service, 
    anomaly_detection_service,
    growth_forecast_service
)
from .model_trainer import ModelTrainer
from plants.models import Plant


@login_required
def prediction_dashboard(request):
    """
    AI预测仪表盘视图
    """
    user_plants = Plant.objects.filter(user=request.user, is_active=True)
    
    # 获取最近的预测
    recent_predictions = []
    for plant in user_plants:
        prediction = HealthPrediction.objects.filter(plant=plant).order_by('-created_at').first()
        if prediction:
            recent_predictions.append({
                'plant': plant,
                'prediction': prediction,
            })
    
    # 获取最近的异常
    recent_anomalies = AnomalyDetection.objects.filter(
        plant__user=request.user,
        is_resolved=False
    ).order_by('-created_at')[:10]
    
    # 统计信息
    stats = {
        'total_plants': user_plants.count(),
        'with_predictions': len(recent_predictions),
        'active_anomalies': recent_anomalies.count(),
    }
    
    # 健康分布
    health_distribution = {
        'excellent': 0,
        'good': 0,
        'fair': 0,
        'poor': 0,
        'critical': 0,
    }
    
    for item in recent_predictions:
        pred = item['prediction']
        score = pred.health_score
        if score >= 90:
            health_distribution['excellent'] += 1
        elif score >= 70:
            health_distribution['good'] += 1
        elif score >= 50:
            health_distribution['fair'] += 1
        elif score >= 30:
            health_distribution['poor'] += 1
        else:
            health_distribution['critical'] += 1
    
    context = {
        'recent_predictions': recent_predictions,
        'recent_anomalies': recent_anomalies,
        'stats': stats,
        'health_distribution': health_distribution,
    }
    return render(request, 'ai_module/dashboard.html', context)


@login_required
def plant_prediction_detail(request, plant_pk):
    """
    植物预测详情视图
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    # 获取预测历史
    predictions = HealthPrediction.objects.filter(
        plant=plant
    ).order_by('-created_at')[:30]
    
    # 获取生长预测
    growth_forecasts = GrowthForecast.objects.filter(
        plant=plant
    ).order_by('-created_at')[:10]
    
    # 获取异常检测历史
    anomalies = AnomalyDetection.objects.filter(
        plant=plant
    ).order_by('-created_at')[:20]
    
    context = {
        'plant': plant,
        'predictions': predictions,
        'growth_forecasts': growth_forecasts,
        'anomalies': anomalies,
    }
    return render(request, 'ai_module/plant_prediction_detail.html', context)


@login_required
@require_POST
def run_health_prediction(request, plant_pk):
    """
    运行健康预测（API端点）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    try:
        prediction = health_prediction_service.predict_plant_health(plant)
        
        return JsonResponse({
            'success': True,
            'prediction': {
                'id': prediction.id,
                'health_score': prediction.health_score,
                'health_status': prediction.health_status,
                'confidence': prediction.confidence,
                'temperature_score': prediction.temperature_score,
                'humidity_score': prediction.humidity_score,
                'light_score': prediction.light_score,
                'soil_moisture_score': prediction.soil_moisture_score,
                'growth_potential': prediction.growth_potential,
                'stress_level': prediction.stress_level,
                'disease_risk': prediction.disease_risk,
                'pest_risk': prediction.pest_risk,
            },
            'message': f'健康预测完成！当前健康评分：{prediction.health_score:.1f}分',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def run_anomaly_detection(request, plant_pk):
    """
    运行异常检测（API端点）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    try:
        anomalies = anomaly_detection_service.detect_anomalies(plant)
        
        return JsonResponse({
            'success': True,
            'anomalies_count': len(anomalies),
            'anomalies': [
                {
                    'id': a.id,
                    'type': a.get_anomaly_type_display(),
                    'severity': a.get_severity_display(),
                    'description': a.description,
                }
                for a in anomalies
            ],
            'message': f'检测到 {len(anomalies)} 个异常' if anomalies else '未检测到异常',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
@require_POST
def run_growth_forecast(request, plant_pk):
    """
    运行生长预测（API端点）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    try:
        days = int(request.POST.get('days', 7))
        
        forecast = growth_forecast_service.forecast_growth(plant, days)
        
        if forecast:
            forecast.save()
            
            return JsonResponse({
                'success': True,
                'forecast': {
                    'id': forecast.id,
                    'period_days': forecast.forecast_period_days,
                    'predicted_height': forecast.predicted_height,
                    'predicted_growth_rate': forecast.predicted_growth_rate,
                    'confidence': forecast.confidence,
                    'forecast_details': forecast.forecast_details,
                },
                'message': f'生长预测完成！预测 {days} 天后生长速率约为 {forecast.predicted_growth_rate:.3f} cm/天',
            })
        else:
            return JsonResponse({
                'success': False,
                'error': '没有足够的数据进行生长预测',
            }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def prediction_history(request, plant_pk):
    """
    预测历史视图
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    # 时间筛选
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    predictions = HealthPrediction.objects.filter(plant=plant)
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            predictions = predictions.filter(created_at__gte=timezone.make_aware(start_dt))
        except ValueError:
            pass
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            predictions = predictions.filter(created_at__lt=timezone.make_aware(end_dt))
        except ValueError:
            pass
    
    predictions = predictions.order_by('-created_at')
    
    # 分页
    paginator = Paginator(predictions, 20)
    page = request.GET.get('page')
    predictions_page = paginator.get_page(page)
    
    context = {
        'plant': plant,
        'predictions': predictions_page,
        'start_date': start_date,
        'end_date': end_date,
    }
    return render(request, 'ai_module/prediction_history.html', context)


@login_required
def anomaly_list(request):
    """
    异常列表视图
    """
    # 获取用户的所有异常
    anomalies = AnomalyDetection.objects.filter(
        plant__user=request.user
    ).order_by('-created_at')
    
    # 筛选参数
    severity = request.GET.get('severity')
    anomaly_type = request.GET.get('anomaly_type')
    is_resolved = request.GET.get('is_resolved')
    
    if severity:
        anomalies = anomalies.filter(severity=severity)
    
    if anomaly_type:
        anomalies = anomalies.filter(anomaly_type=anomaly_type)
    
    if is_resolved is not None and is_resolved != '':
        anomalies = anomalies.filter(is_resolved=is_resolved == 'true')
    
    # 分页
    paginator = Paginator(anomalies, 30)
    page = request.GET.get('page')
    anomalies_page = paginator.get_page(page)
    
    context = {
        'anomalies': anomalies_page,
        'severities': AnomalyDetection.SEVERITY_CHOICES,
        'anomaly_types': AnomalyDetection.ANOMALY_TYPE_CHOICES,
        'selected_severity': severity,
        'selected_type': anomaly_type,
        'selected_resolved': is_resolved,
    }
    return render(request, 'ai_module/anomaly_list.html', context)


@login_required
@require_POST
def resolve_anomaly(request, anomaly_pk):
    """
    解决异常（API端点）
    """
    anomaly = get_object_or_404(
        AnomalyDetection, 
        pk=anomaly_pk, 
        plant__user=request.user
    )
    
    try:
        anomaly.is_resolved = True
        anomaly.resolved_at = timezone.now()
        anomaly.resolution_notes = request.POST.get('notes', '')
        anomaly.save()
        
        return JsonResponse({
            'success': True,
            'message': '异常已标记为已解决',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def model_training_records(request):
    """
    模型训练记录视图
    """
    records = ModelTrainingRecord.objects.all().order_by('-created_at')
    
    # 分页
    paginator = Paginator(records, 20)
    page = request.GET.get('page')
    records_page = paginator.get_page(page)
    
    context = {
        'records': records_page,
    }
    return render(request, 'ai_module/training_records.html', context)


@login_required
@require_POST
def train_model(request):
    """
    训练模型（API端点）
    """
    try:
        model_type = request.POST.get('model_type', 'RandomForest')
        use_grid_search = request.POST.get('use_grid_search', 'false') == 'true'
        
        # 获取所有有传感器数据的植物
        from sensors.models import SensorData
        plants_with_data = Plant.objects.filter(
            sensor_data__isnull=False
        ).distinct()
        
        if plants_with_data.count() < 5:
            return JsonResponse({
                'success': False,
                'error': '需要至少5个有传感器数据的植物来训练模型',
            }, status=400)
        
        # 创建训练器
        trainer = ModelTrainer(model_type)
        
        # 准备数据
        X, y, feature_names = trainer.prepare_training_data(list(plants_with_data), hours_back=168)
        
        if X.empty:
            return JsonResponse({
                'success': False,
                'error': '无法准备训练数据失败',
            }, status=400)
        
        # 训练模型
        result = trainer.train(X, y, use_grid_search=use_grid_search)
        
        return JsonResponse({
            'success': True,
            'result': result,
            'feature_count': len(feature_names),
            'sample_count': len(X),
            'message': f'模型训练完成！训练R²: {result["train_r2"]:.3f}, 验证R²: {result["val_r2"]:.3f}',
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
        }, status=500)


@login_required
def get_prediction_chart_data(request, plant_pk):
    """
    获取预测图表数据（API端点）
    """
    plant = get_object_or_404(Plant, pk=plant_pk, user=request.user)
    
    # 获取最近30天的预测数据
    predictions = HealthPrediction.objects.filter(
        plant=plant,
        created_at__gte=timezone.now() - timedelta(days=30)
    ).order_by('created_at')
    
    chart_data = {
        'labels': [],
        'health_scores': [],
        'temperature_scores': [],
        'humidity_scores': [],
        'light_scores': [],
        'soil_moisture_scores': [],
    }
    
    for pred in predictions:
        chart_data['labels'].append(pred.created_at.strftime('%Y-%m-%d'))
        chart_data['health_scores'].append(float(pred.health_score))
        chart_data['temperature_scores'].append(float(pred.temperature_score))
        chart_data['humidity_scores'].append(float(pred.humidity_score))
        chart_data['light_scores'].append(float(pred.light_score))
        chart_data['soil_moisture_scores'].append(float(pred.soil_moisture_score))
    
    return JsonResponse({
        'success': True,
        'chart_data': chart_data,
    })
