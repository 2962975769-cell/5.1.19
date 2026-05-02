"""
AI模块数据模型
包含健康预测、模型训练记录、异常检测、生长预测等模型
"""
from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from json import JSONEncoder

User = get_user_model()


class CustomJSONEncoder(JSONEncoder):
    """自定义JSON编码器"""
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, timedelta):
            return obj.total_seconds()
        return super().default(obj)


class HealthPrediction(models.Model):
    """
    植物健康预测模型
    存储AI预测的植物健康状态
    """
    HEALTH_STATUS_CHOICES = (
        ('improving', '改善中'),
        ('stable', '稳定'),
        ('declining', '下降中'),
        ('critical', '危险'),
    )
    
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='health_predictions',
        verbose_name='植物'
    )
    health_score = models.FloatField(
        default=80.0,
        verbose_name='健康评分(0-100)'
    )
    health_status = models.CharField(
        max_length=20,
        choices=HEALTH_STATUS_CHOICES,
        default='stable',
        verbose_name='健康状态'
    )
    confidence = models.FloatField(
        default=0.5,
        verbose_name='预测置信度(0-1)'
    )
    
    # 各环境因子评分
    temperature_score = models.FloatField(
        default=50.0,
        verbose_name='温度评分'
    )
    humidity_score = models.FloatField(
        default=50.0,
        verbose_name='湿度评分'
    )
    light_score = models.FloatField(
        default=50.0,
        verbose_name='光照评分'
    )
    soil_moisture_score = models.FloatField(
        default=50.0,
        verbose_name='土壤湿度评分'
    )
    
    # 预测指标
    growth_potential = models.FloatField(
        default=0.5,
        verbose_name='生长潜力(0-1)'
    )
    stress_level = models.FloatField(
        default=0.0,
        verbose_name='胁迫程度(0-1)'
    )
    disease_risk = models.FloatField(
        default=0.0,
        verbose_name='病害风险(0-1)'
    )
    pest_risk = models.FloatField(
        default=0.0,
        verbose_name='虫害风险(0-1)'
    )
    
    # 预测详情
    feature_importance = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='特征重要性'
    )
    prediction_details = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='预测详情'
    )
    suggestions = models.JSONField(
        encoder=CustomJSONEncoder,
        default=list,
        verbose_name='建议列表'
    )
    
    # 数据范围
    data_start_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='数据开始时间'
    )
    data_end_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='数据结束时间'
    )
    data_points_count = models.IntegerField(
        default=0,
        verbose_name='数据点数量'
    )
    
    # 模型信息
    model_type = models.CharField(
        max_length=50,
        default='RuleBased',
        verbose_name='模型类型'
    )
    model_version = models.CharField(
        max_length=20,
        default='1.0.0',
        verbose_name='模型版本'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'ai_health_prediction'
        verbose_name = '健康预测记录'
        verbose_name_plural = '健康预测记录'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['plant', '-created_at']),
        ]

    def __str__(self):
        return f"{self.plant.name} - {self.health_score:.0f}分 - {self.created_at}"


class ModelTrainingRecord(models.Model):
    """
    模型训练记录模型
    存储模型训练的详细信息
    """
    MODEL_TYPE_CHOICES = (
        ('RandomForest', '随机森林'),
        ('GradientBoosting', '梯度提升'),
        ('Ridge', '岭回归'),
        ('Lasso', 'Lasso回归'),
        ('ElasticNet', '弹性网'),
        ('XGBoost', 'XGBoost'),
        ('RuleBased', '基于规则'),
    )
    
    TRAINING_STATUS_CHOICES = (
        ('running', '训练中'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
    )
    
    model_type = models.CharField(
        max_length=50,
        choices=MODEL_TYPE_CHOICES,
        default='RandomForest',
        verbose_name='模型类型'
    )
    version = models.CharField(
        max_length=20,
        default='1.0.0',
        verbose_name='版本号'
    )
    status = models.CharField(
        max_length=20,
        choices=TRAINING_STATUS_CHOICES,
        default='running',
        verbose_name='训练状态'
    )
    
    # 训练参数
    training_params = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='训练参数'
    )
    hyperparameters = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='超参数'
    )
    
    # 数据集信息
    training_samples = models.IntegerField(
        default=0,
        verbose_name='训练样本数'
    )
    validation_samples = models.IntegerField(
        default=0,
        verbose_name='验证样本数'
    )
    test_samples = models.IntegerField(
        default=0,
        verbose_name='测试样本数'
    )
    feature_count = models.IntegerField(
        default=0,
        verbose_name='特征数量'
    )
    
    # 评估指标
    train_r2 = models.FloatField(
        null=True,
        blank=True,
        verbose_name='训练集R²'
    )
    val_r2 = models.FloatField(
        null=True,
        blank=True,
        verbose_name='验证集R²'
    )
    test_r2 = models.FloatField(
        null=True,
        blank=True,
        verbose_name='测试集R²'
    )
    train_mae = models.FloatField(
        null=True,
        blank=True,
        verbose_name='训练集MAE'
    )
    val_mae = models.FloatField(
        null=True,
        blank=True,
        verbose_name='验证集MAE'
    )
    test_mae = models.FloatField(
        null=True,
        blank=True,
        verbose_name='测试集MAE'
    )
    
    # 训练详情
    error_message = models.TextField(
        blank=True,
        null=True,
        verbose_name='错误信息'
    )
    training_log = models.TextField(
        blank=True,
        null=True,
        verbose_name='训练日志'
    )
    
    # 特征重要性
    feature_importance = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='特征重要性'
    )
    
    # 时间信息
    start_time = models.DateTimeField(
        default=timezone.now,
        verbose_name='开始时间'
    )
    end_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='结束时间'
    )
    duration_seconds = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='训练耗时(秒)'
    )
    
    trained_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='model_trainings',
        verbose_name='训练人'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'ai_model_training_record'
        verbose_name = '模型训练记录'
        verbose_name_plural = '模型训练记录'
        ordering = ['-start_time']

    def __str__(self):
        return f"{self.get_model_type_display()} v{self.version} - {self.get_status_display()}"


class AnomalyDetection(models.Model):
    """
    异常检测模型
    存储传感器数据中的异常检测结果
    """
    ANOMALY_TYPE_CHOICES = (
        ('temperature_spike', '温度骤变'),
        ('humidity_drop', '湿度骤降'),
        ('humidity_spike', '湿度骤升'),
        ('light_fluctuation', '光照波动'),
        ('soil_dryout', '土壤变干'),
        ('soil_overwater', '土壤过湿'),
        ('sensor_offline', '传感器离线'),
        ('data_corruption', '数据损坏'),
        ('unusual_pattern', '异常模式'),
    )
    
    SEVERITY_CHOICES = (
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('critical', '危急'),
    )
    
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='anomalies',
        verbose_name='植物'
    )
    anomaly_type = models.CharField(
        max_length=50,
        choices=ANOMALY_TYPE_CHOICES,
        verbose_name='异常类型'
    )
    severity = models.CharField(
        max_length=20,
        choices=SEVERITY_CHOICES,
        default='medium',
        verbose_name='严重程度'
    )
    anomaly_score = models.FloatField(
        default=0.5,
        verbose_name='异常分数(0-1)'
    )
    
    # 异常详情
    description = models.TextField(
        verbose_name='异常描述'
    )
    affected_feature = models.CharField(
        max_length=50,
        verbose_name='受影响的特征'
    )
    current_value = models.FloatField(
        null=True,
        blank=True,
        verbose_name='当前值'
    )
    expected_range_min = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预期范围最小值'
    )
    expected_range_max = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预期范围最大值'
    )
    
    # 建议操作
    suggested_actions = models.JSONField(
        encoder=CustomJSONEncoder,
        default=list,
        verbose_name='建议操作列表'
    )
    
    # 检测详情
    detection_details = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='检测详情'
    )
    
    # 处理状态
    is_resolved = models.BooleanField(
        default=False,
        verbose_name='是否已解决'
    )
    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='解决时间'
    )
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_anomalies',
        verbose_name='解决人'
    )
    resolution_notes = models.TextField(
        blank=True,
        null=True,
        verbose_name='解决说明'
    )
    
    # 相关数据
    start_time = models.DateTimeField(
        verbose_name='异常开始时间'
    )
    end_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='异常结束时间'
    )
    data_points_affected = models.IntegerField(
        default=1,
        verbose_name='受影响的数据点数'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'ai_anomaly_detection'
        verbose_name = '异常检测记录'
        verbose_name_plural = '异常检测记录'
        ordering = ['-created_at', '-severity']
        indexes = [
            models.Index(fields=['plant', '-created_at']),
            models.Index(fields=['is_resolved', 'severity']),
        ]

    def __str__(self):
        return f"{self.plant.name} - {self.get_anomaly_type_display()} - {self.get_severity_display()}"


class GrowthForecast(models.Model):
    """
    生长预测模型
    存储植物生长趋势预测结果
    """
    FORECAST_HORIZON_CHOICES = (
        (1, '1天'),
        (3, '3天'),
        (7, '7天'),
        (14, '14天'),
        (30, '30天'),
    )
    
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='growth_forecasts',
        verbose_name='植物'
    )
    forecast_horizon_days = models.IntegerField(
        choices=FORECAST_HORIZON_CHOICES,
        default=7,
        verbose_name='预测天数'
    )
    
    # 预测结果
    predicted_growth_rate = models.FloatField(
        verbose_name='预测生长率(%)'
    )
    predicted_height_cm = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预测高度(cm)'
    )
    predicted_health_score = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预测健康评分'
    )
    
    # 预测区间
    lower_bound_growth = models.FloatField(
        null=True,
        blank=True,
        verbose_name='生长率下界(%)'
    )
    upper_bound_growth = models.FloatField(
        null=True,
        blank=True,
        verbose_name='生长率上界(%)'
    )
    confidence_interval = models.FloatField(
        default=0.95,
        verbose_name='置信区间'
    )
    
    # 环境预测
    predicted_temperature = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预测温度(°C)'
    )
    predicted_humidity = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预测湿度(%)'
    )
    predicted_light = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预测光照(lux)'
    )
    predicted_soil_moisture = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预测土壤湿度(%)'
    )
    
    # 预测详情
    forecast_data = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='预测数据详情'
    )
    forecast_timeseries = models.JSONField(
        encoder=CustomJSONEncoder,
        default=list,
        verbose_name='预测时间序列'
    )
    
    # 风险评估
    risk_assessment = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='风险评估'
    )
    recommended_actions = models.JSONField(
        encoder=CustomJSONEncoder,
        default=list,
        verbose_name='推荐操作'
    )
    
    # 模型信息
    model_type = models.CharField(
        max_length=50,
        default='RuleBased',
        verbose_name='模型类型'
    )
    model_confidence = models.FloatField(
        default=0.7,
        verbose_name='模型置信度'
    )
    
    # 验证（实际值）
    actual_growth_rate = models.FloatField(
        null=True,
        blank=True,
        verbose_name='实际生长率(%)'
    )
    actual_health_score = models.FloatField(
        null=True,
        blank=True,
        verbose_name='实际健康评分'
    )
    prediction_accuracy = models.FloatField(
        null=True,
        blank=True,
        verbose_name='预测准确率'
    )
    
    forecast_date = models.DateField(
        verbose_name='预测日期'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'ai_growth_forecast'
        verbose_name = '生长预测记录'
        verbose_name_plural = '生长预测记录'
        ordering = ['-forecast_date', '-created_at']
        indexes = [
            models.Index(fields=['plant', '-forecast_date']),
        ]

    def __str__(self):
        return f"{self.plant.name} - {self.forecast_horizon_days}天预测 - {self.forecast_date}"
