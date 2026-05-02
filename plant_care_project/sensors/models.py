from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

User = get_user_model()


class SensorDevice(models.Model):
    """
    传感器设备模型
    """
    DEVICE_STATUS_CHOICES = (
        ('active', '在线'),
        ('inactive', '离线'),
        ('maintenance', '维护中'),
        ('error', '错误'),
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='sensor_devices',
        verbose_name='所属用户'
    )
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sensor_devices',
        verbose_name='绑定植物'
    )
    
    # 设备基本信息
    device_id = models.CharField(
        max_length=50,
        unique=True,
        verbose_name='设备ID'
    )
    name = models.CharField(
        max_length=100,
        verbose_name='设备名称'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='设备描述'
    )
    
    # 设备状态
    status = models.CharField(
        max_length=20,
        choices=DEVICE_STATUS_CHOICES,
        default='inactive',
        verbose_name='设备状态'
    )
    battery_level = models.FloatField(
        default=100.0,
        verbose_name='电池电量(%)'
    )
    signal_strength = models.FloatField(
        default=0.0,
        verbose_name='信号强度(%)'
    )
    
    # 传感器配置
    has_temperature_sensor = models.BooleanField(
        default=True,
        verbose_name='是否有温度传感器'
    )
    has_humidity_sensor = models.BooleanField(
        default=True,
        verbose_name='是否有湿度传感器'
    )
    has_light_sensor = models.BooleanField(
        default=True,
        verbose_name='是否有光照传感器'
    )
    has_soil_moisture_sensor = models.BooleanField(
        default=True,
        verbose_name='是否有土壤湿度传感器'
    )
    has_soil_ph_sensor = models.BooleanField(
        default=False,
        verbose_name='是否有土壤PH传感器'
    )
    has_ec_sensor = models.BooleanField(
        default=False,
        verbose_name='是否有电导率传感器'
    )
    
    # 数据采集配置
    sampling_interval = models.IntegerField(
        default=300,
        verbose_name='采样间隔(秒)'
    )
    is_simulated = models.BooleanField(
        default=True,
        verbose_name='是否为模拟设备'
    )
    
    # 位置信息
    location_lat = models.FloatField(
        blank=True,
        null=True,
        verbose_name='纬度'
    )
    location_lon = models.FloatField(
        blank=True,
        null=True,
        verbose_name='经度'
    )
    
    last_seen = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='最后活跃时间'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='更新时间'
    )

    class Meta:
        db_table = 'sensor_device'
        verbose_name = '传感器设备'
        verbose_name_plural = '传感器设备'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.device_id})"

    def bind_plant(self, plant):
        """绑定植物"""
        self.plant = plant
        plant.has_sensor = True
        plant.save()
        self.save()

    def unbind_plant(self):
        """解绑植物"""
        if self.plant:
            plant = self.plant
            self.plant = None
            plant.has_sensor = plant.sensor_devices.exclude(pk=self.pk).exists()
            plant.save()
            self.save()


class SensorData(models.Model):
    """
    传感器数据模型 - 时序数据
    """
    sensor_device = models.ForeignKey(
        SensorDevice,
        on_delete=models.CASCADE,
        related_name='sensor_data',
        verbose_name='所属设备'
    )
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sensor_data',
        verbose_name='关联植物'
    )
    
    # 环境参数
    temperature = models.FloatField(
        blank=True,
        null=True,
        verbose_name='温度(°C)'
    )
    humidity = models.FloatField(
        blank=True,
        null=True,
        verbose_name='相对湿度(%)'
    )
    light_intensity = models.FloatField(
        blank=True,
        null=True,
        verbose_name='光照强度(lux)'
    )
    soil_moisture = models.FloatField(
        blank=True,
        null=True,
        verbose_name='土壤湿度(%)'
    )
    soil_ph = models.FloatField(
        blank=True,
        null=True,
        verbose_name='土壤PH值'
    )
    ec_value = models.FloatField(
        blank=True,
        null=True,
        verbose_name='电导率(mS/cm)'
    )
    
    # 环境状态标记
    temperature_status = models.CharField(
        max_length=20,
        choices=(
            ('normal', '正常'),
            ('too_low', '过低'),
            ('too_high', '过高'),
        ),
        default='normal',
        verbose_name='温度状态'
    )
    humidity_status = models.CharField(
        max_length=20,
        choices=(
            ('normal', '正常'),
            ('too_low', '过低'),
            ('too_high', '过高'),
        ),
        default='normal',
        verbose_name='湿度状态'
    )
    light_status = models.CharField(
        max_length=20,
        choices=(
            ('normal', '正常'),
            ('too_low', '过低'),
            ('too_high', '过高'),
        ),
        default='normal',
        verbose_name='光照状态'
    )
    soil_moisture_status = models.CharField(
        max_length=20,
        choices=(
            ('normal', '正常'),
            ('too_low', '过低'),
            ('too_high', '过高'),
        ),
        default='normal',
        verbose_name='土壤湿度状态'
    )
    
    # 数据质量
    is_valid = models.BooleanField(
        default=True,
        verbose_name='数据是否有效'
    )
    data_quality_score = models.FloatField(
        default=100.0,
        verbose_name='数据质量评分'
    )
    
    timestamp = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name='采集时间'
    )

    class Meta:
        db_table = 'sensor_data'
        verbose_name = '传感器数据'
        verbose_name_plural = '传感器数据'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['sensor_device', '-timestamp']),
            models.Index(fields=['plant', '-timestamp']),
            models.Index(fields=['timestamp']),
        ]

    def __str__(self):
        return f"Sensor Data - {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"

    def calculate_statuses(self, plant=None):
        """
        根据植物的理想环境参数计算各参数的状态
        """
        if plant is None:
            plant = self.plant
        
        if plant and plant.species:
            species = plant.species
            
            # 计算温度状态
            if self.temperature is not None:
                if self.temperature < species.ideal_temperature_min:
                    self.temperature_status = 'too_low'
                elif self.temperature > species.ideal_temperature_max:
                    self.temperature_status = 'too_high'
                else:
                    self.temperature_status = 'normal'
            
            # 计算湿度状态
            if self.humidity is not None:
                if self.humidity < species.ideal_humidity_min:
                    self.humidity_status = 'too_low'
                elif self.humidity > species.ideal_humidity_max:
                    self.humidity_status = 'too_high'
                else:
                    self.humidity_status = 'normal'
            
            # 计算光照状态
            if self.light_intensity is not None:
                if self.light_intensity < species.ideal_light_min:
                    self.light_status = 'too_low'
                elif self.light_intensity > species.ideal_light_max:
                    self.light_status = 'too_high'
                else:
                    self.light_status = 'normal'
            
            # 计算土壤湿度状态
            if self.soil_moisture is not None:
                if self.soil_moisture < species.ideal_soil_moisture_min:
                    self.soil_moisture_status = 'too_low'
                elif self.soil_moisture > species.ideal_soil_moisture_max:
                    self.soil_moisture_status = 'too_high'
                else:
                    self.soil_moisture_status = 'normal'


class SensorAlert(models.Model):
    """
    传感器警报模型
    """
    ALERT_LEVEL_CHOICES = (
        ('info', '信息'),
        ('warning', '警告'),
        ('error', '错误'),
        ('critical', '严重'),
    )
    
    ALERT_TYPE_CHOICES = (
        ('temperature', '温度异常'),
        ('humidity', '湿度异常'),
        ('light', '光照异常'),
        ('soil_moisture', '土壤湿度异常'),
        ('soil_ph', '土壤PH异常'),
        ('battery', '电池电量低'),
        ('device_offline', '设备离线'),
        ('data_loss', '数据丢失'),
        ('other', '其他'),
    )
    
    sensor_device = models.ForeignKey(
        SensorDevice,
        on_delete=models.CASCADE,
        related_name='alerts',
        verbose_name='所属设备'
    )
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sensor_alerts',
        verbose_name='关联植物'
    )
    sensor_data = models.ForeignKey(
        SensorData,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='关联传感器数据'
    )
    
    alert_type = models.CharField(
        max_length=30,
        choices=ALERT_TYPE_CHOICES,
        verbose_name='警报类型'
    )
    alert_level = models.CharField(
        max_length=20,
        choices=ALERT_LEVEL_CHOICES,
        default='warning',
        verbose_name='警报级别'
    )
    message = models.TextField(
        verbose_name='警报信息'
    )
    
    # 异常值信息
    current_value = models.FloatField(
        blank=True,
        null=True,
        verbose_name='当前值'
    )
    threshold_min = models.FloatField(
        blank=True,
        null=True,
        verbose_name='阈值下限'
    )
    threshold_max = models.FloatField(
        blank=True,
        null=True,
        verbose_name='阈值上限'
    )
    
    # 状态
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否活跃'
    )
    is_acknowledged = models.BooleanField(
        default=False,
        verbose_name='是否已确认'
    )
    acknowledged_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='确认时间'
    )
    acknowledged_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='acknowledged_alerts',
        verbose_name='确认人'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'sensor_alert'
        verbose_name = '传感器警报'
        verbose_name_plural = '传感器警报'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_alert_type_display()} - {self.get_alert_level_display()}"

    def acknowledge(self, user):
        """确认警报"""
        self.is_acknowledged = True
        self.acknowledged_by = user
        from django.utils import timezone
        self.acknowledged_at = timezone.now()
        self.is_active = False
        self.save()
