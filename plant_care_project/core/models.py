"""
配置管理模块
提供全局配置、植物品种阈值配置和运行时配置管理
支持配置继承、版本控制和热更新
"""
import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, TypeVar, Type
from datetime import datetime, date
from decimal import Decimal
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone
from django.core.cache import cache


class CustomJSONEncoder(DjangoJSONEncoder):
    """自定义JSON编码器"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        elif isinstance(obj, date):
            return obj.isoformat()
        return super().default(obj)


T = TypeVar('T')


class ConfigurationCategory(models.TextChoices):
    """配置类别"""
    GLOBAL = 'global', '全局配置'
    THRESHOLD = 'threshold', '阈值配置'
    ALERT = 'alert', '警报配置'
    RECOMMENDATION = 'recommendation', '建议配置'
    ML = 'ml', '机器学习配置'


class ConfigurationScope(models.TextChoices):
    """配置作用域"""
    SYSTEM = 'system', '系统级'
    SPECIES = 'species', '品种级'
    PLANT = 'plant', '植株级'
    USER = 'user', '用户级'


class SystemConfiguration(models.Model):
    """
    系统配置表
    存储全局配置参数，支持JSON结构和类型安全
    """
    key = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
        verbose_name='配置键'
    )
    value = models.JSONField(
        encoder=CustomJSONEncoder,
        verbose_name='配置值'
    )
    category = models.CharField(
        max_length=50,
        choices=ConfigurationCategory.choices,
        default=ConfigurationCategory.GLOBAL,
        db_index=True,
        verbose_name='配置类别'
    )
    scope = models.CharField(
        max_length=50,
        choices=ConfigurationScope.choices,
        default=ConfigurationScope.SYSTEM,
        verbose_name='作用域'
    )
    scope_id = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='作用域ID'
    )
    parent_key = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name='父配置键'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='配置描述'
    )
    default_value = models.JSONField(
        encoder=CustomJSONEncoder,
        null=True,
        blank=True,
        verbose_name='默认值'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    is_encrypted = models.BooleanField(
        default=False,
        verbose_name='是否加密'
    )
    validation_schema = models.JSONField(
        encoder=CustomJSONEncoder,
        null=True,
        blank=True,
        verbose_name='验证规则'
    )
    version = models.IntegerField(
        default=1,
        verbose_name='版本号'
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
        db_table = 'system_configuration'
        verbose_name = '系统配置'
        verbose_name_plural = '系统配置'
        unique_together = ['key', 'scope', 'scope_id']
        indexes = [
            models.Index(fields=['key', 'category', 'is_active']),
            models.Index(fields=['scope', 'scope_id']),
        ]

    def __str__(self):
        return f"{self.key}: {self.value}"
    
    @property
    def resolved_value(self) -> Any:
        """获取解析后的值（考虑继承）"""
        if self.parent_key and self.parent_key != self.key:
            try:
                parent = SystemConfiguration.objects.get(key=self.parent_key)
                return self.value if self.value is not None else parent.resolved_value
            except SystemConfiguration.DoesNotExist:
                pass
        return self.value
    
    @property
    def effective_value(self) -> Any:
        """获取有效值"""
        if self.value is None:
            return self.default_value
        return self.value
    
    @classmethod
    def get_or_create_default(
        cls, 
        key: str, 
        default_value: Any, 
        category: str = ConfigurationCategory.GLOBAL,
        description: str = ''
    ) -> 'SystemConfiguration':
        """获取或创建默认配置"""
        config, created = cls.objects.get_or_create(
            key=key,
            defaults={
                'value': default_value,
                'default_value': default_value,
                'category': category,
                'description': description,
            }
        )
        if not created and config.value is None:
            config.value = default_value
            config.save()
        return config
    
    @classmethod
    def get_value(cls, key: str, default: Any = None) -> Any:
        """获取配置值"""
        try:
            config = cls.objects.get(key=key, is_active=True)
            return config.effective_value
        except cls.DoesNotExist:
            return default
    
    @classmethod
    def get_by_category(cls, category: str) -> Dict[str, 'SystemConfiguration']:
        """按类别获取配置"""
        configs = cls.objects.filter(category=category, is_active=True)
        return {c.key: c for c in configs}


class PlantThresholdProfile(models.Model):
    """
    植物阈值配置配置文件
    定义一组环境阈值，可被多个植物品种复用
    """
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='配置名称'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='描述'
    )
    
    # 温度阈值
    temp_ideal_min = models.FloatField(
        default=18.0,
        verbose_name='理想最低温度(°C)'
    )
    temp_ideal_max = models.FloatField(
        default=25.0,
        verbose_name='理想最高温度(°C)'
    )
    temp_warning_low = models.FloatField(
        default=12.0,
        verbose_name='低温警告阈值(°C)'
    )
    temp_warning_high = models.FloatField(
        default=30.0,
        verbose_name='高温警告阈值(°C)'
    )
    temp_critical_low = models.FloatField(
        default=5.0,
        verbose_name='低温危险阈值(°C)'
    )
    temp_critical_high = models.FloatField(
        default=35.0,
        verbose_name='高温危险阈值(°C)'
    )
    temp_spike_threshold = models.FloatField(
        default=5.0,
        verbose_name='温度骤变阈值(°C/小时)'
    )
    
    # 湿度阈值
    humidity_ideal_min = models.FloatField(
        default=45.0,
        verbose_name='理想最低湿度(%)'
    )
    humidity_ideal_max = models.FloatField(
        default=65.0,
        verbose_name='理想最高湿度(%)'
    )
    humidity_warning_low = models.FloatField(
        default=35.0,
        verbose_name='低湿警告阈值(%)'
    )
    humidity_warning_high = models.FloatField(
        default=75.0,
        verbose_name='高湿警告阈值(%)'
    )
    humidity_critical_low = models.FloatField(
        default=25.0,
        verbose_name='低湿危险阈值(%)'
    )
    humidity_critical_high = models.FloatField(
        default=85.0,
        verbose_name='高湿危险阈值(%)'
    )
    humidity_drop_threshold = models.FloatField(
        default=20.0,
        verbose_name='湿度骤降阈值(%/小时)'
    )
    
    # 光照阈值
    light_ideal_min = models.FloatField(
        default=2000.0,
        verbose_name='理想最低光照(lux)'
    )
    light_ideal_max = models.FloatField(
        default=8000.0,
        verbose_name='理想最高光照(lux)'
    )
    light_warning_low = models.FloatField(
        default=1000.0,
        verbose_name='低光警告阈值(lux)'
    )
    light_warning_high = models.FloatField(
        default=15000.0,
        verbose_name='高光警告阈值(lux)'
    )
    light_critical_low = models.FloatField(
        default=300.0,
        verbose_name='低光危险阈值(lux)'
    )
    light_critical_high = models.FloatField(
        default=25000.0,
        verbose_name='高光危险阈值(lux)'
    )
    light_fluctuation_threshold = models.FloatField(
        default=5000.0,
        verbose_name='光照波动阈值(lux/小时)'
    )
    
    # 土壤湿度阈值
    soil_moisture_ideal_min = models.FloatField(
        default=35.0,
        verbose_name='理想最低土壤湿度(%)'
    )
    soil_moisture_ideal_max = models.FloatField(
        default=55.0,
        verbose_name='理想最高土壤湿度(%)'
    )
    soil_moisture_warning_low = models.FloatField(
        default=25.0,
        verbose_name='土壤低湿警告阈值(%)'
    )
    soil_moisture_warning_high = models.FloatField(
        default=65.0,
        verbose_name='土壤高湿警告阈值(%)'
    )
    soil_moisture_critical_low = models.FloatField(
        default=15.0,
        verbose_name='土壤低湿危险阈值(%)'
    )
    soil_moisture_critical_high = models.FloatField(
        default=80.0,
        verbose_name='土壤高湿危险阈值(%)'
    )
    soil_dryout_threshold = models.FloatField(
        default=10.0,
        verbose_name='土壤变干阈值(%/小时)'
    )
    soil_overwater_threshold = models.FloatField(
        default=15.0,
        verbose_name='土壤过湿阈值(%/小时)'
    )
    
    # 评分权重
    temp_score_weight = models.FloatField(
        default=0.25,
        verbose_name='温度评分权重'
    )
    humidity_score_weight = models.FloatField(
        default=0.25,
        verbose_name='湿度评分权重'
    )
    light_score_weight = models.FloatField(
        default=0.25,
        verbose_name='光照评分权重'
    )
    soil_score_weight = models.FloatField(
        default=0.25,
        verbose_name='土壤湿度评分权重'
    )
    
    is_default = models.BooleanField(
        default=False,
        verbose_name='是否为默认配置'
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
        db_table = 'plant_threshold_profile'
        verbose_name = '植物阈值配置文件'
        verbose_name_plural = '植物阈值配置文件'
        ordering = ['name']

    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        """保存时确保只有一个默认配置"""
        if self.is_default:
            PlantThresholdProfile.objects.filter(
                is_default=True
            ).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)
    
    @classmethod
    def get_default(cls) -> 'PlantThresholdProfile':
        """获取默认配置文件"""
        default = cls.objects.filter(is_default=True).first()
        if default:
            return default
        return cls._create_default_profile()
    
    @classmethod
    def _create_default_profile(cls) -> 'PlantThresholdProfile':
        """创建默认配置文件"""
        return cls.objects.create(
            name='通用植物配置',
            description='适用于大多数室内观叶植物的通用阈值配置',
            is_default=True,
        )
    
    def to_dict(self) -> Dict[str, float]:
        """转换为字典"""
        return {
            'temp_ideal_min': self.temp_ideal_min,
            'temp_ideal_max': self.temp_ideal_max,
            'temp_warning_low': self.temp_warning_low,
            'temp_warning_high': self.temp_warning_high,
            'temp_critical_low': self.temp_critical_low,
            'temp_critical_high': self.temp_critical_high,
            'temp_spike_threshold': self.temp_spike_threshold,
            'humidity_ideal_min': self.humidity_ideal_min,
            'humidity_ideal_max': self.humidity_ideal_max,
            'humidity_warning_low': self.humidity_warning_low,
            'humidity_warning_high': self.humidity_warning_high,
            'humidity_critical_low': self.humidity_critical_low,
            'humidity_critical_high': self.humidity_critical_high,
            'humidity_drop_threshold': self.humidity_drop_threshold,
            'light_ideal_min': self.light_ideal_min,
            'light_ideal_max': self.light_ideal_max,
            'light_warning_low': self.light_warning_low,
            'light_warning_high': self.light_warning_high,
            'light_critical_low': self.light_critical_low,
            'light_critical_high': self.light_critical_high,
            'light_fluctuation_threshold': self.light_fluctuation_threshold,
            'soil_moisture_ideal_min': self.soil_moisture_ideal_min,
            'soil_moisture_ideal_max': self.soil_moisture_ideal_max,
            'soil_moisture_warning_low': self.soil_moisture_warning_low,
            'soil_moisture_warning_high': self.soil_moisture_warning_high,
            'soil_moisture_critical_low': self.soil_moisture_critical_low,
            'soil_moisture_critical_high': self.soil_moisture_critical_high,
            'soil_dryout_threshold': self.soil_dryout_threshold,
            'soil_overwater_threshold': self.soil_overwater_threshold,
            'temp_score_weight': self.temp_score_weight,
            'humidity_score_weight': self.humidity_score_weight,
            'light_score_weight': self.light_score_weight,
            'soil_score_weight': self.soil_score_weight,
        }


class PlantSpecificThreshold(models.Model):
    """
    特定植物的阈值配置
    允许为单个植物或植物品种配置自定义阈值
    """
    plant = models.OneToOneField(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='threshold_config',
        null=True,
        blank=True,
        verbose_name='植物'
    )
    species = models.OneToOneField(
        'plants.PlantSpecies',
        on_delete=models.CASCADE,
        related_name='threshold_config',
        null=True,
        blank=True,
        verbose_name='植物品种'
    )
    profile = models.ForeignKey(
        PlantThresholdProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='specific_configs',
        verbose_name='基础配置文件'
    )
    
    # 覆盖的温度阈值
    temp_ideal_min = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最低温度(°C)'
    )
    temp_ideal_max = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最高温度(°C)'
    )
    temp_warning_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='低温警告阈值(°C)'
    )
    temp_warning_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='高温警告阈值(°C)'
    )
    temp_critical_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='低温危险阈值(°C)'
    )
    temp_critical_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='高温危险阈值(°C)'
    )
    
    # 覆盖的湿度阈值
    humidity_ideal_min = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最低湿度(%)'
    )
    humidity_ideal_max = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最高湿度(%)'
    )
    humidity_warning_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='低湿警告阈值(%)'
    )
    humidity_warning_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='高湿警告阈值(%)'
    )
    humidity_critical_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='低湿危险阈值(%)'
    )
    humidity_critical_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='高湿危险阈值(%)'
    )
    
    # 覆盖的光照阈值
    light_ideal_min = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最低光照(lux)'
    )
    light_ideal_max = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最高光照(lux)'
    )
    light_warning_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='低光警告阈值(lux)'
    )
    light_warning_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='高光警告阈值(lux)'
    )
    light_critical_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='低光危险阈值(lux)'
    )
    light_critical_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='高光危险阈值(lux)'
    )
    
    # 覆盖的土壤湿度阈值
    soil_moisture_ideal_min = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最低土壤湿度(%)'
    )
    soil_moisture_ideal_max = models.FloatField(
        null=True,
        blank=True,
        verbose_name='理想最高土壤湿度(%)'
    )
    soil_moisture_warning_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='土壤低湿警告阈值(%)'
    )
    soil_moisture_warning_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='土壤高湿警告阈值(%)'
    )
    soil_moisture_critical_low = models.FloatField(
        null=True,
        blank=True,
        verbose_name='土壤低湿危险阈值(%)'
    )
    soil_moisture_critical_high = models.FloatField(
        null=True,
        blank=True,
        verbose_name='土壤高湿危险阈值(%)'
    )
    
    notes = models.TextField(
        blank=True,
        null=True,
        verbose_name='配置说明'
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
        db_table = 'plant_specific_threshold'
        verbose_name = '植物特定阈值配置'
        verbose_name_plural = '植物特定阈值配置'

    def __str__(self):
        if self.plant:
            return f"{self.plant.name} - 阈值配置"
        elif self.species:
            return f"{self.species.name} - 阈值配置"
        return "阈值配置"


@dataclass
class ThresholdValues:
    """阈值值数据类"""
    # 温度
    temp_ideal_min: float = 18.0
    temp_ideal_max: float = 25.0
    temp_warning_low: float = 12.0
    temp_warning_high: float = 30.0
    temp_critical_low: float = 5.0
    temp_critical_high: float = 35.0
    temp_spike_threshold: float = 5.0
    
    # 湿度
    humidity_ideal_min: float = 45.0
    humidity_ideal_max: float = 65.0
    humidity_warning_low: float = 35.0
    humidity_warning_high: float = 75.0
    humidity_critical_low: float = 25.0
    humidity_critical_high: float = 85.0
    humidity_drop_threshold: float = 20.0
    
    # 光照
    light_ideal_min: float = 2000.0
    light_ideal_max: float = 8000.0
    light_warning_low: float = 1000.0
    light_warning_high: float = 15000.0
    light_critical_low: float = 300.0
    light_critical_high: float = 25000.0
    light_fluctuation_threshold: float = 5000.0
    
    # 土壤湿度
    soil_moisture_ideal_min: float = 35.0
    soil_moisture_ideal_max: float = 55.0
    soil_moisture_warning_low: float = 25.0
    soil_moisture_warning_high: float = 65.0
    soil_moisture_critical_low: float = 15.0
    soil_moisture_critical_high: float = 80.0
    soil_dryout_threshold: float = 10.0
    soil_overwater_threshold: float = 15.0
    
    # 权重
    temp_score_weight: float = 0.25
    humidity_score_weight: float = 0.25
    light_score_weight: float = 0.25
    soil_score_weight: float = 0.25


class ThresholdResolver:
    """
    阈值解析器
    按优先级解析阈值配置：
    1. 植物特定配置 (PlantSpecificThreshold.plant)
    2. 品种特定配置 (PlantSpecificThreshold.species)
    3. 品种理想参数 (PlantSpecies.ideal_*)
    4. 配置文件 (PlantThresholdProfile)
    5. 默认配置
    """
    
    def __init__(self, plant=None):
        self.plant = plant
        self._cached_values: Optional[ThresholdValues] = None
    
    def _resolve(self) -> ThresholdValues:
        """解析阈值"""
        values = ThresholdValues()
        
        # 获取默认配置文件作为基础
        default_profile = PlantThresholdProfile.get_default()
        if default_profile:
            self._apply_profile(values, default_profile)
        
        # 如果有植物，应用更高级别的配置
        if self.plant:
            # 应用品种理想参数
            if self.plant.species:
                self._apply_species_defaults(values, self.plant.species)
                
                # 应用品种特定配置
                try:
                    species_config = PlantSpecificThreshold.objects.get(
                        species=self.plant.species
                    )
                    self._apply_specific_config(values, species_config)
                except PlantSpecificThreshold.DoesNotExist:
                    pass
            
            # 应用植物特定配置（最高优先级）
            try:
                plant_config = PlantSpecificThreshold.objects.get(
                    plant=self.plant
                )
                self._apply_specific_config(values, plant_config)
                
                # 应用关联的配置文件
                if plant_config.profile:
                    self._apply_profile(values, plant_config.profile)
            except PlantSpecificThreshold.DoesNotExist:
                pass
        
        return values
    
    def _apply_profile(self, values: ThresholdValues, profile: PlantThresholdProfile):
        """应用配置文件"""
        for field_name in profile.to_dict().keys():
            profile_value = getattr(profile, field_name, None)
            if profile_value is not None:
                setattr(values, field_name, profile_value)
    
    def _apply_species_defaults(self, values: ThresholdValues, species):
        """应用品种理想参数"""
        # 从PlantSpecies模型映射
        if species.ideal_temperature_min is not None:
            values.temp_ideal_min = species.ideal_temperature_min
        if species.ideal_temperature_max is not None:
            values.temp_ideal_max = species.ideal_temperature_max
        if species.ideal_humidity_min is not None:
            values.humidity_ideal_min = species.ideal_humidity_min
        if species.ideal_humidity_max is not None:
            values.humidity_ideal_max = species.ideal_humidity_max
        if species.ideal_light_min is not None:
            values.light_ideal_min = species.ideal_light_min
        if species.ideal_light_max is not None:
            values.light_ideal_max = species.ideal_light_max
        if species.ideal_soil_moisture_min is not None:
            values.soil_moisture_ideal_min = species.ideal_soil_moisture_min
        if species.ideal_soil_moisture_max is not None:
            values.soil_moisture_ideal_max = species.ideal_soil_moisture_max
    
    def _apply_specific_config(self, values: ThresholdValues, config: PlantSpecificThreshold):
        """应用特定配置"""
        # 温度
        if config.temp_ideal_min is not None:
            values.temp_ideal_min = config.temp_ideal_min
        if config.temp_ideal_max is not None:
            values.temp_ideal_max = config.temp_ideal_max
        if config.temp_warning_low is not None:
            values.temp_warning_low = config.temp_warning_low
        if config.temp_warning_high is not None:
            values.temp_warning_high = config.temp_warning_high
        if config.temp_critical_low is not None:
            values.temp_critical_low = config.temp_critical_low
        if config.temp_critical_high is not None:
            values.temp_critical_high = config.temp_critical_high
        
        # 湿度
        if config.humidity_ideal_min is not None:
            values.humidity_ideal_min = config.humidity_ideal_min
        if config.humidity_ideal_max is not None:
            values.humidity_ideal_max = config.humidity_ideal_max
        if config.humidity_warning_low is not None:
            values.humidity_warning_low = config.humidity_warning_low
        if config.humidity_warning_high is not None:
            values.humidity_warning_high = config.humidity_warning_high
        if config.humidity_critical_low is not None:
            values.humidity_critical_low = config.humidity_critical_low
        if config.humidity_critical_high is not None:
            values.humidity_critical_high = config.humidity_critical_high
        
        # 光照
        if config.light_ideal_min is not None:
            values.light_ideal_min = config.light_ideal_min
        if config.light_ideal_max is not None:
            values.light_ideal_max = config.light_ideal_max
        if config.light_warning_low is not None:
            values.light_warning_low = config.light_warning_low
        if config.light_warning_high is not None:
            values.light_warning_high = config.light_warning_high
        if config.light_critical_low is not None:
            values.light_critical_low = config.light_critical_low
        if config.light_critical_high is not None:
            values.light_critical_high = config.light_critical_high
        
        # 土壤湿度
        if config.soil_moisture_ideal_min is not None:
            values.soil_moisture_ideal_min = config.soil_moisture_ideal_min
        if config.soil_moisture_ideal_max is not None:
            values.soil_moisture_ideal_max = config.soil_moisture_ideal_max
        if config.soil_moisture_warning_low is not None:
            values.soil_moisture_warning_low = config.soil_moisture_warning_low
        if config.soil_moisture_warning_high is not None:
            values.soil_moisture_warning_high = config.soil_moisture_warning_high
        if config.soil_moisture_critical_low is not None:
            values.soil_moisture_critical_low = config.soil_moisture_critical_low
        if config.soil_moisture_critical_high is not None:
            values.soil_moisture_critical_high = config.soil_moisture_critical_high
    
    @property
    def values(self) -> ThresholdValues:
        """获取解析后的阈值值"""
        if self._cached_values is None:
            self._cached_values = self._resolve()
        return self._cached_values
    
    def evaluate_temperature(self, value: float) -> Dict[str, Any]:
        """评估温度"""
        v = self.values
        if value < v.temp_critical_low or value > v.temp_critical_high:
            return {'level': 'critical', 'score': 20.0, 'is_in_range': False}
        elif value < v.temp_warning_low or value > v.temp_warning_high:
            return {'level': 'warning', 'score': 50.0, 'is_in_range': False}
        elif value < v.temp_ideal_min or value > v.temp_ideal_max:
            ideal_avg = (v.temp_ideal_min + v.temp_ideal_max) / 2
            deviation = abs(value - ideal_avg)
            range_size = v.temp_ideal_max - v.temp_ideal_min
            score = 100 - (deviation / range_size * 50) if range_size > 0 else 75
            return {'level': 'acceptable', 'score': max(70, score), 'is_in_range': True}
        else:
            return {'level': 'ideal', 'score': 100.0, 'is_in_range': True}
    
    def evaluate_humidity(self, value: float) -> Dict[str, Any]:
        """评估湿度"""
        v = self.values
        if value < v.humidity_critical_low or value > v.humidity_critical_high:
            return {'level': 'critical', 'score': 20.0, 'is_in_range': False}
        elif value < v.humidity_warning_low or value > v.humidity_warning_high:
            return {'level': 'warning', 'score': 50.0, 'is_in_range': False}
        elif value < v.humidity_ideal_min or value > v.humidity_ideal_max:
            ideal_avg = (v.humidity_ideal_min + v.humidity_ideal_max) / 2
            deviation = abs(value - ideal_avg)
            range_size = v.humidity_ideal_max - v.humidity_ideal_min
            score = 100 - (deviation / range_size * 50) if range_size > 0 else 75
            return {'level': 'acceptable', 'score': max(70, score), 'is_in_range': True}
        else:
            return {'level': 'ideal', 'score': 100.0, 'is_in_range': True}
    
    def evaluate_light(self, value: float) -> Dict[str, Any]:
        """评估光照"""
        v = self.values
        if value < v.light_critical_low or value > v.light_critical_high:
            return {'level': 'critical', 'score': 20.0, 'is_in_range': False}
        elif value < v.light_warning_low or value > v.light_warning_high:
            return {'level': 'warning', 'score': 50.0, 'is_in_range': False}
        elif value < v.light_ideal_min or value > v.light_ideal_max:
            ideal_avg = (v.light_ideal_min + v.light_ideal_max) / 2
            deviation = abs(value - ideal_avg)
            range_size = v.light_ideal_max - v.light_ideal_min
            score = 100 - (deviation / range_size * 50) if range_size > 0 else 75
            return {'level': 'acceptable', 'score': max(70, score), 'is_in_range': True}
        else:
            return {'level': 'ideal', 'score': 100.0, 'is_in_range': True}
    
    def evaluate_soil_moisture(self, value: float) -> Dict[str, Any]:
        """评估土壤湿度"""
        v = self.values
        if value < v.soil_moisture_critical_low or value > v.soil_moisture_critical_high:
            return {'level': 'critical', 'score': 20.0, 'is_in_range': False}
        elif value < v.soil_moisture_warning_low or value > v.soil_moisture_warning_high:
            return {'level': 'warning', 'score': 50.0, 'is_in_range': False}
        elif value < v.soil_moisture_ideal_min or value > v.soil_moisture_ideal_max:
            ideal_avg = (v.soil_moisture_ideal_min + v.soil_moisture_ideal_max) / 2
            deviation = abs(value - ideal_avg)
            range_size = v.soil_moisture_ideal_max - v.soil_moisture_ideal_min
            score = 100 - (deviation / range_size * 50) if range_size > 0 else 75
            return {'level': 'acceptable', 'score': max(70, score), 'is_in_range': True}
        else:
            return {'level': 'ideal', 'score': 100.0, 'is_in_range': True}


class ConfigService:
    """
    配置服务类
    提供配置的管理、缓存和热更新功能
    """
    
    CACHE_PREFIX = 'config:'
    CACHE_TIMEOUT = 300  # 5分钟
    
    @classmethod
    def get(cls, key: str, default: Any = None) -> Any:
        """获取配置值"""
        cache_key = f"{cls.CACHE_PREFIX}{key}"
        value = cache.get(cache_key)
        
        if value is None:
            value = SystemConfiguration.get_value(key, default)
            if value is not None:
                cache.set(cache_key, value, cls.CACHE_TIMEOUT)
        
        return value
    
    @classmethod
    def get_threshold_resolver(cls, plant=None) -> ThresholdResolver:
        """获取阈值解析器"""
        return ThresholdResolver(plant)
    
    @classmethod
    def get_anomaly_thresholds(cls, plant=None) -> Dict[str, float]:
        """获取异常检测阈值"""
        resolver = cls.get_threshold_resolver(plant)
        v = resolver.values
        return {
            'temperature_spike': v.temp_spike_threshold,
            'humidity_drop': v.humidity_drop_threshold,
            'light_fluctuation': v.light_fluctuation_threshold,
            'soil_dryout': v.soil_dryout_threshold,
            'soil_overwater': v.soil_overwater_threshold,
        }
    
    @classmethod
    def get_score_weights(cls, plant=None) -> Dict[str, float]:
        """获取评分权重"""
        resolver = cls.get_threshold_resolver(plant)
        v = resolver.values
        return {
            'temperature': v.temp_score_weight,
            'humidity': v.humidity_score_weight,
            'light': v.light_score_weight,
            'soil_moisture': v.soil_score_weight,
        }
    
    @classmethod
    def set(cls, key: str, value: Any, category: str = ConfigurationCategory.GLOBAL) -> bool:
        """设置配置值"""
        try:
            config, created = SystemConfiguration.objects.get_or_create(
                key=key,
                defaults={'value': value, 'category': category}
            )
            if not created:
                config.value = value
                config.version += 1
                config.save()
            
            # 清除缓存
            cache.delete(f"{cls.CACHE_PREFIX}{key}")
            return True
        except Exception:
            return False
    
    @classmethod
    def invalidate_cache(cls, key: str = None):
        """使缓存失效"""
        if key:
            cache.delete(f"{cls.CACHE_PREFIX}{key}")
        else:
            # 清除所有配置缓存
            cache.delete_pattern(f"{cls.CACHE_PREFIX}*")
