from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

User = get_user_model()


class HealthPrediction(models.Model):
    """
    植物健康预测模型
    存储AI模型对植物健康的预测结果
    """
    PREDICTION_STATUS_CHOICES = (
        ('improving', '改善中'),
        ('stable', '稳定'),
        ('declining', '下降中'),
        ('critical', '危险'),
    )
    
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='health_predictions',
        verbose_name='所属植物'
    )
    sensor_data = models.ForeignKey(
        'sensors.SensorData',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='predictions',
        verbose_name='关联传感器数据'
    )
    
    # 预测结果
    health_score = models.FloatField(
        verbose_name='预测健康评分(0-100)'
    )
    health_status = models.CharField(
        max_length=20,
        choices=PREDICTION_STATUS_CHOICES,
        default='stable',
        verbose_name='健康趋势'
    )
    confidence = models.FloatField(
        default=0.0,
        verbose_name='预测置信度'
    )
    
    # 各环境因子对健康的影响评分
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
    
    # 预测的生长趋势
    growth_potential = models.FloatField(
        default=0.5,
        verbose_name='生长潜力(0-1)'
    )
    stress_level = models.FloatField(
        default=0.0,
        verbose_name='胁迫程度(0-1)'
    )
    
    # 风险评估
    disease_risk = models.FloatField(
        default=0.0,
        verbose_name='病害风险(0-1)'
    )
    pest_risk = models.FloatField(
        default=0.0,
        verbose_name='虫害风险(0-1)'
    )
    
    # 特征重要性
    feature_importance = models.JSONField(
        default=dict,
        verbose_name='特征重要性'
    )
    
    # 预测详情
    prediction_details = models.JSONField(
        default=dict,
        verbose_name='预测详情'
    )
    
    # 用于训练的数据范围
    data_start_time = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='数据开始时间'
    )
    data_end_time = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='数据结束时间'
    )
    data_points_count = models.IntegerField(
        default=0,
        verbose_name='数据点数量'
    )
    
    # 模型信息
    model_version = models.CharField(
        max_length=50,
        default='1.0.0',
        verbose_name='模型版本'
    )
    model_type = models.CharField(
        max_length=50,
        default='RandomForest',
        verbose_name='模型类型'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name='预测时间'
    )
    prediction_date = models.DateField(
        blank=True,
        null=True,
        db_index=True,
        verbose_name='预测日期'
    )

    class Meta:
        db_table = 'health_prediction'
        verbose_name = '健康预测'
        verbose_name_plural = '健康预测'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['plant', '-created_at']),
            models.Index(fields=['prediction_date']),
        ]

    def __str__(self):
        return f"{self.plant.name} - 健康评分: {self.health_score:.1f}"

    def save(self, *args, **kwargs):
        if self.created_at:
            self.prediction_date = self.created_at.date()
        super().save(*args, **kwargs)


class ModelTrainingRecord(models.Model):
    """
    模型训练记录模型
    记录每次模型训练的详细信息
    """
    TRAINING_STATUS_CHOICES = (
        ('pending', '等待中'),
        ('running', '训练中'),
        ('completed', '已完成'),
        ('failed', '失败'),
    )
    
    model_name = models.CharField(
        max_length=100,
        verbose_name='模型名称'
    )
    model_version = models.CharField(
        max_length=50,
        verbose_name='模型版本'
    )
    model_type = models.CharField(
        max_length=50,
        default='RandomForest',
        verbose_name='模型类型'
    )
    
    # 训练状态
    status = models.CharField(
        max_length=20,
        choices=TRAINING_STATUS_CHOICES,
        default='pending',
        verbose_name='训练状态'
    )
    
    # 训练参数
    hyperparameters = models.JSONField(
        default=dict,
        verbose_name='超参数'
    )
    
    # 训练数据信息
    training_samples = models.IntegerField(
        default=0,
        verbose_name='训练样本数'
    )
    validation_samples = models.IntegerField(
        default=0,
        verbose_name='验证样本数'
    )
    feature_count = models.IntegerField(
        default=0,
        verbose_name='特征数量'
    )
    
    # 模型评估指标
    train_mse = models.FloatField(
        blank=True,
        null=True,
        verbose_name='训练集MSE'
    )
    train_r2 = models.FloatField(
        blank=True,
        null=True,
        verbose_name='训练集R²'
    )
    val_mse = models.FloatField(
        blank=True,
        null=True,
        verbose_name='验证集MSE'
    )
    val_r2 = models.FloatField(
        blank=True,
        null=True,
        verbose_name='验证集R²'
    )
    
    # 特征重要性
    feature_importance = models.JSONField(
        default=dict,
        verbose_name='特征重要性'
    )
    
    # 错误信息
    error_message = models.TextField(
        blank=True,
        null=True,
        verbose_name='错误信息'
    )
    
    # 时间信息
    started_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='开始时间'
    )
    completed_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='完成时间'
    )
    training_duration_seconds = models.FloatField(
        blank=True,
        null=True,
        verbose_name='训练时长(秒)'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'model_training_record'
        verbose_name = '模型训练记录'
        verbose_name_plural = '模型训练记录'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.model_name} v{self.model_version} - {self.get_status_display()}"


class AnomalyDetection(models.Model):
    """
    异常检测模型
    存储异常检测的结果
    """
    ANOMALY_TYPE_CHOICES = (
        ('temperature_spike', '温度骤变'),
        ('humidity_drop', '湿度骤降'),
        ('light_fluctuation', '光照波动'),
        ('soil_dryout', '土壤干涸'),
        ('soil_overwater', '土壤过湿'),
        ('sensor_fault', '传感器故障'),
        ('pattern_change', '模式变化'),
        ('other', '其他异常'),
    )
    
    SEVERITY_CHOICES = (
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('critical', '严重'),
    )
    
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='anomalies',
        verbose_name='所属植物'
    )
    sensor_device = models.ForeignKey(
        'sensors.SensorDevice',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='anomalies',
        verbose_name='关联传感器设备'
    )
    sensor_data = models.ForeignKey(
        'sensors.SensorData',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='anomalies',
        verbose_name='关联传感器数据'
    )
    
    # 异常信息
    anomaly_type = models.CharField(
        max_length=30,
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
        default=0.0,
        verbose_name='异常分数'
    )
    description = models.TextField(
        verbose_name='异常描述'
    )
    
    # 异常数据点
    affected_feature = models.CharField(
        max_length=50,
        verbose_name='受影响特征'
    )
    current_value = models.FloatField(
        blank=True,
        null=True,
        verbose_name='当前值'
    )
    expected_range_min = models.FloatField(
        blank=True,
        null=True,
        verbose_name='预期最小值'
    )
    expected_range_max = models.FloatField(
        blank=True,
        null=True,
        verbose_name='预期最大值'
    )
    
    # 检测详情
    detection_details = models.JSONField(
        default=dict,
        verbose_name='检测详情'
    )
    
    # 状态
    is_resolved = models.BooleanField(
        default=False,
        verbose_name='是否已解决'
    )
    resolved_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='解决时间'
    )
    resolution_notes = models.TextField(
        blank=True,
        null=True,
        verbose_name='解决备注'
    )
    
    # 建议的解决方案
    suggested_actions = models.JSONField(
        default=list,
        verbose_name='建议操作'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name='检测时间'
    )

    class Meta:
        db_table = 'anomaly_detection'
        verbose_name = '异常检测'
        verbose_name_plural = '异常检测'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['plant', '-created_at']),
            models.Index(fields=['is_resolved']),
        ]

    def __str__(self):
        return f"{self.get_anomaly_type_display()} - {self.get_severity_display()}"


class GrowthForecast(models.Model):
    """
    生长预测模型
    存储植物生长趋势的预测结果
    """
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='growth_forecasts',
        verbose_name='所属植物'
    )
    
    # 预测时间范围
    forecast_period_days = models.IntegerField(
        default=7,
        verbose_name='预测天数'
    )
    forecast_date = models.DateField(
        verbose_name='预测起始日期'
    )
    
    # 预测结果
    predicted_height = models.FloatField(
        blank=True,
        null=True,
        verbose_name='预测高度(cm)'
    )
    predicted_growth_rate = models.FloatField(
        default=0.0,
        verbose_name='预测生长速率(cm/天)'
    )
    
    # 置信区间
    prediction_lower = models.FloatField(
        blank=True,
        null=True,
        verbose_name='预测下限'
    )
    prediction_upper = models.FloatField(
        blank=True,
        null=True,
        verbose_name='预测上限'
    )
    
    # 影响因素
    environmental_factors = models.JSONField(
        default=dict,
        verbose_name='环境影响因素'
    )
    
    # 历史数据参考
    historical_data_points = models.IntegerField(
        default=0,
        verbose_name='历史数据点数量'
    )
    
    # 模型信息
    model_type = models.CharField(
        max_length=50,
        default='ARIMA',
        verbose_name='模型类型'
    )
    confidence = models.FloatField(
        default=0.0,
        verbose_name='预测置信度'
    )
    
    # 预测详情（包含每一天的预测）
    forecast_details = models.JSONField(
        default=list,
        verbose_name='预测详情'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'growth_forecast'
        verbose_name = '生长预测'
        verbose_name_plural = '生长预测'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.plant.name} - {self.forecast_period_days}天预测"
