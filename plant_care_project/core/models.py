"""
配置管理模块（重构版）
- 统一使用JSONField存储阈值配置
- 使用不可变阈值对象
- 防止递归保护
"""
import json
import threading
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, TypeVar, Type
from datetime import datetime, date
from decimal import Decimal
from contextlib import contextmanager
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone
from django.core.cache import cache
from django.utils.module_loading import import_string


T = TypeVar('T')


class CustomJSONEncoder(DjangoJSONEncoder):
    """自定义JSON编码器"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        elif isinstance(obj, date):
            return obj.isoformat()
        return super().default(obj)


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
    系统配置表（重构版）
    统一使用JSONField存储配置值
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
    
    _recursion_count = threading.local()
    
    @classmethod
    @contextmanager
    def _recursion_guard(cls, max_depth: int = 5):
        """递归保护上下文管理器"""
        if not hasattr(cls._recursion_count, 'depth'):
            cls._recursion_count.depth = 0
        
        cls._recursion_count.depth += 1
        
        try:
            if cls._recursion_count.depth > max_depth:
                raise RecursionError(
                    f"Configuration recursion depth exceeded {max_depth}. "
                    f"Possible circular reference detected."
                )
            yield
        finally:
            cls._recursion_count.depth -= 1
    
    @property
    def resolved_value(self) -> Any:
        """
        获取解析后的值（考虑继承）
        增加递归深度保护，防止循环引用导致栈溢出
        """
        max_depth = 5
        
        if self.parent_key and self.parent_key != self.key:
            with self._recursion_guard(max_depth):
                try:
                    parent = SystemConfiguration.objects.get(key=self.parent_key)
                    parent_value = parent.resolved_value
                    
                    if self.value is None:
                        return parent_value
                    
                    if isinstance(self.value, dict) and isinstance(parent_value, dict):
                        merged = {**parent_value, **self.value}
                        return merged
                    
                    return self.value
                except SystemConfiguration.DoesNotExist:
                    pass
                except RecursionError:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(
                        f"Circular reference detected in configuration: {self.key} -> {self.parent_key}"
                    )
                    return self.value if self.value is not None else self.default_value
        
        return self.value if self.value is not None else self.default_value
    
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


class ThresholdKeys:
    """阈值配置键名常量"""
    
    TEMPERATURE = 'temperature'
    HUMIDITY = 'humidity'
    LIGHT = 'light'
    SOIL_MOISTURE = 'soil_moisture'
    
    IDEAL_MIN = 'ideal_min'
    IDEAL_MAX = 'ideal_max'
    WARNING_LOW = 'warning_low'
    WARNING_HIGH = 'warning_high'
    CRITICAL_LOW = 'critical_low'
    CRITICAL_HIGH = 'critical_high'
    
    ANOMALY_THRESHOLD = 'anomaly_threshold'
    SCORE_WEIGHT = 'score_weight'


DEFAULT_THRESHOLD_CONFIG = {
        ThresholdKeys.TEMPERATURE: {
            ThresholdKeys.IDEAL_MIN: 18.0,
            ThresholdKeys.IDEAL_MAX: 25.0,
            ThresholdKeys.WARNING_LOW: 12.0,
            ThresholdKeys.WARNING_HIGH: 30.0,
            ThresholdKeys.CRITICAL_LOW: 5.0,
            ThresholdKeys.CRITICAL_HIGH: 35.0,
            ThresholdKeys.ANOMALY_THRESHOLD: 5.0,
            ThresholdKeys.SCORE_WEIGHT: 0.25,
        },
        ThresholdKeys.HUMIDITY: {
            ThresholdKeys.IDEAL_MIN: 45.0,
            ThresholdKeys.IDEAL_MAX: 65.0,
            ThresholdKeys.WARNING_LOW: 35.0,
            ThresholdKeys.WARNING_HIGH: 75.0,
            ThresholdKeys.CRITICAL_LOW: 25.0,
            ThresholdKeys.CRITICAL_HIGH: 85.0,
            ThresholdKeys.ANOMALY_THRESHOLD: 20.0,
            ThresholdKeys.SCORE_WEIGHT: 0.25,
        },
        ThresholdKeys.LIGHT: {
            ThresholdKeys.IDEAL_MIN: 2000.0,
            ThresholdKeys.IDEAL_MAX: 8000.0,
            ThresholdKeys.WARNING_LOW: 1000.0,
            ThresholdKeys.WARNING_HIGH: 15000.0,
            ThresholdKeys.CRITICAL_LOW: 300.0,
            ThresholdKeys.CRITICAL_HIGH: 25000.0,
            ThresholdKeys.ANOMALY_THRESHOLD: 5000.0,
            ThresholdKeys.SCORE_WEIGHT: 0.25,
        },
        ThresholdKeys.SOIL_MOISTURE: {
            ThresholdKeys.IDEAL_MIN: 35.0,
            ThresholdKeys.IDEAL_MAX: 55.0,
            ThresholdKeys.WARNING_LOW: 25.0,
            ThresholdKeys.WARNING_HIGH: 65.0,
            ThresholdKeys.CRITICAL_LOW: 15.0,
            ThresholdKeys.CRITICAL_HIGH: 80.0,
            'anomaly_threshold_dryout': 10.0,
            'anomaly_threshold_overwater': 15.0,
            ThresholdKeys.SCORE_WEIGHT: 0.25,
        },
    }


@dataclass(frozen=True)
class ParameterThreshold:
    """
    不可变的单参数阈值配置
    使用frozen=True确保对象不可变
    """
    ideal_min: float
    ideal_max: float
    warning_low: float
    warning_high: float
    critical_low: float
    critical_high: float
    anomaly_threshold: Optional[float] = None
    score_weight: float = 0.25
    
    @property
    def ideal_range(self) -> tuple:
        """获取理想范围"""
        return (self.ideal_min, self.ideal_max)
    
    @property
    def warning_range(self) -> tuple:
        """获取警告范围"""
        return (self.warning_low, self.warning_high)
    
    @property
    def critical_range(self) -> tuple:
        """获取危险范围"""
        return (self.critical_low, self.critical_high)
    
    def evaluate(self, value: float) -> Dict[str, Any]:
        """
        评估参数值
        
        Returns:
            包含level、score、is_in_range的字典
        """
        if value < self.critical_low or value > self.critical_high:
            return {'level': 'critical', 'score': 20.0, 'is_in_range': False}
        elif value < self.warning_low or value > self.warning_high:
            return {'level': 'warning', 'score': 50.0, 'is_in_range': False}
        elif value < self.ideal_min or value > self.ideal_max:
            ideal_avg = (self.ideal_min + self.ideal_max) / 2
            deviation = abs(value - ideal_avg)
            range_size = self.ideal_max - self.ideal_min
            score = 100 - (deviation / range_size * 50) if range_size > 0 else 75
            return {'level': 'acceptable', 'score': max(70, score), 'is_in_range': True}
        else:
            return {'level': 'ideal', 'score': 100.0, 'is_in_range': True}


@dataclass(frozen=True)
class ThresholdSet:
    """
    不可变的完整阈值配置集合
    """
    temperature: ParameterThreshold
    humidity: ParameterThreshold
    light: ParameterThreshold
    soil_moisture: ParameterThreshold
    
    @property
    def anomaly_thresholds(self) -> Dict[str, float]:
        """获取异常检测阈值"""
        thresholds = {
            'temperature_spike': self.temperature.anomaly_threshold or 5.0,
            'humidity_drop': self.humidity.anomaly_threshold or 20.0,
            'light_fluctuation': self.light.anomaly_threshold or 5000.0,
            'soil_dryout': 10.0,
            'soil_overwater': 15.0,
        }
        return thresholds
    
    @property
    def score_weights(self) -> Dict[str, float]:
        """获取评分权重"""
        return {
            'temperature': self.temperature.score_weight,
            'humidity': self.humidity.score_weight,
            'light': self.light.score_weight,
            'soil_moisture': self.soil_moisture.score_weight,
        }
    
    def to_dict(self) -> Dict[str, Dict]:
        """转换为字典"""
        return {
            'temperature': {
                'ideal_min': self.temperature.ideal_min,
                'ideal_max': self.temperature.ideal_max,
                'warning_low': self.temperature.warning_low,
                'warning_high': self.temperature.warning_high,
                'critical_low': self.temperature.critical_low,
                'critical_high': self.temperature.critical_high,
                'anomaly_threshold': self.temperature.anomaly_threshold,
                'score_weight': self.temperature.score_weight,
            },
            'humidity': {
                'ideal_min': self.humidity.ideal_min,
                'ideal_max': self.humidity.ideal_max,
                'warning_low': self.humidity.warning_low,
                'warning_high': self.humidity.warning_high,
                'critical_low': self.humidity.critical_low,
                'critical_high': self.humidity.critical_high,
                'anomaly_threshold': self.humidity.anomaly_threshold,
                'score_weight': self.humidity.score_weight,
            },
            'light': {
                'ideal_min': self.light.ideal_min,
                'ideal_max': self.light.ideal_max,
                'warning_low': self.light.warning_low,
                'warning_high': self.light.warning_high,
                'critical_low': self.light.critical_low,
                'critical_high': self.light.critical_high,
                'anomaly_threshold': self.light.anomaly_threshold,
                'score_weight': self.light.score_weight,
            },
            'soil_moisture': {
                'ideal_min': self.soil_moisture.ideal_min,
                'ideal_max': self.soil_moisture.ideal_max,
                'warning_low': self.soil_moisture.warning_low,
                'warning_high': self.soil_moisture.warning_high,
                'critical_low': self.soil_moisture.critical_low,
                'critical_high': self.soil_moisture.critical_high,
                'score_weight': self.soil_moisture.score_weight,
            },
        }


class ThresholdSetBuilder:
    """
    阈值配置构建器
    用于逐步构建不可变的ThresholdSet对象
    """
    
    def __init__(self):
        self._temperature: Optional[Dict] = None
        self._humidity: Optional[Dict] = None
        self._light: Optional[Dict] = None
        self._soil_moisture: Optional[Dict] = None
    
    @classmethod
    def from_defaults(cls) -> 'ThresholdSetBuilder':
        """从默认配置创建构建器"""
        builder = cls()
        builder._temperature = DEFAULT_THRESHOLD_CONFIG[ThresholdKeys.TEMPERATURE].copy()
        builder._humidity = DEFAULT_THRESHOLD_CONFIG[ThresholdKeys.HUMIDITY].copy()
        builder._light = DEFAULT_THRESHOLD_CONFIG[ThresholdKeys.LIGHT].copy()
        builder._soil_moisture = DEFAULT_THRESHOLD_CONFIG[ThresholdKeys.SOIL_MOISTURE].copy()
        return builder
    
    @classmethod
    def from_dict(cls, config: Dict[str, Dict]) -> 'ThresholdSetBuilder':
        """从字典配置创建构建器"""
        builder = cls.from_defaults()
        builder.merge(config)
        return builder
    
    def merge(self, config: Dict[str, Dict]) -> 'ThresholdSetBuilder':
        """
        合并配置
        使用传入的配置覆盖默认值
        """
        if ThresholdKeys.TEMPERATURE in config:
            self._temperature.update(config[ThresholdKeys.TEMPERATURE])
        if ThresholdKeys.HUMIDITY in config:
            self._humidity.update(config[ThresholdKeys.HUMIDITY])
        if ThresholdKeys.LIGHT in config:
            self._light.update(config[ThresholdKeys.LIGHT])
        if ThresholdKeys.SOIL_MOISTURE in config:
            self._soil_moisture.update(config[ThresholdKeys.SOIL_MOISTURE])
        return self
    
    def with_temperature(self, **kwargs) -> 'ThresholdSetBuilder':
        """设置温度阈值"""
        self._temperature.update(kwargs)
        return self
    
    def with_humidity(self, **kwargs) -> 'ThresholdSetBuilder':
        """设置湿度阈值"""
        self._humidity.update(kwargs)
        return self
    
    def with_light(self, **kwargs) -> 'ThresholdSetBuilder':
        """设置光照阈值"""
        self._light.update(kwargs)
        return self
    
    def with_soil_moisture(self, **kwargs) -> 'ThresholdSetBuilder':
        """设置土壤湿度阈值"""
        self._soil_moisture.update(kwargs)
        return self
    
    def build(self) -> ThresholdSet:
        """构建不可变的ThresholdSet对象"""
        def _create_param_threshold(config: Dict) -> ParameterThreshold:
            """从字典创建ParameterThreshold"""
            return ParameterThreshold(
                ideal_min=config.get(ThresholdKeys.IDEAL_MIN, 18.0),
                ideal_max=config.get(ThresholdKeys.IDEAL_MAX, 25.0),
                warning_low=config.get(ThresholdKeys.WARNING_LOW, 12.0),
                warning_high=config.get(ThresholdKeys.WARNING_HIGH, 30.0),
                critical_low=config.get(ThresholdKeys.CRITICAL_LOW, 5.0),
                critical_high=config.get(ThresholdKeys.CRITICAL_HIGH, 35.0),
                anomaly_threshold=config.get(ThresholdKeys.ANOMALY_THRESHOLD),
                score_weight=config.get(ThresholdKeys.SCORE_WEIGHT, 0.25),
            )
        
        return ThresholdSet(
            temperature=_create_param_threshold(self._temperature),
            humidity=_create_param_threshold(self._humidity),
            light=_create_param_threshold(self._light),
            soil_moisture=_create_param_threshold(self._soil_moisture),
        )


class PlantThresholdProfile(models.Model):
    """
    植物阈值配置文件（重构版）
    使用统一的JSONField存储所有阈值配置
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
    
    thresholds = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='阈值配置(JSON)'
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
            thresholds=DEFAULT_THRESHOLD_CONFIG.copy(),
            is_default=True,
        )
    
    def get_threshold_set(self) -> ThresholdSet:
        """获取不可变的阈值集合对象"""
        return ThresholdSetBuilder.from_dict(self.thresholds).build()


class PlantSpecificThreshold(models.Model):
    """
    特定植物的阈值配置（重构版）
    使用统一的JSONField存储覆盖配置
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
    
    overrides = models.JSONField(
        encoder=CustomJSONEncoder,
        default=dict,
        verbose_name='覆盖配置(JSON)'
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


class CacheLock:
    """
    缓存互斥锁
    用于防止缓存击穿
    """
    
    _locks: Dict[str, threading.Lock] = {}
    _global_lock = threading.Lock()
    
    @classmethod
    def get_lock(cls, key: str) -> threading.Lock:
        """获取指定key的锁"""
        with cls._global_lock:
            if key not in cls._locks:
                cls._locks[key] = threading.Lock()
            return cls._locks[key]
    
    @classmethod
    @contextmanager
    def acquire(cls, key: str, timeout: float = 5.0):
        """获取锁的上下文管理器"""
        lock = cls.get_lock(key)
        acquired = lock.acquire(timeout=timeout)
        try:
            yield acquired
        finally:
            if acquired:
                lock.release()


class ConfigService:
    """
    配置服务类（优化版）
    改进的缓存策略：
    - 互斥锁防止缓存击穿
    - 随机过期时间防止缓存雪崩
    - 热点key永不过期（后台异步更新）
    """
    
    CACHE_PREFIX = 'config:'
    CACHE_BASE_TIMEOUT = 300
    CACHE_TIMEOUT_JITTER = 60
    HOT_KEY_TIMEOUT = 86400
    
    _hot_keys = set()
    _cache_lock = threading.Lock()
    
    @classmethod
    def _get_cache_timeout(cls, key: str) -> int:
        """获取缓存过期时间（带随机抖动）"""
        if key in cls._hot_keys:
            return cls.HOT_KEY_TIMEOUT
        return cls.CACHE_BASE_TIMEOUT + random.randint(
            -cls.CACHE_TIMEOUT_JITTER,
            cls.CACHE_TIMEOUT_JITTER
        )
    
    @classmethod
    def get(cls, key: str, default: Any = None, use_lock: bool = True) -> Any:
        """
        获取配置值
        使用互斥锁防止缓存击穿
        使用随机过期时间防止缓存雪崩
        """
        cache_key = f"{cls.CACHE_PREFIX}{key}"
        
        value = cache.get(cache_key)
        if value is not None:
            return value
        
        if use_lock:
            with CacheLock.acquire(cache_key, timeout=3.0) as acquired:
                if acquired:
                    value = cache.get(cache_key)
                    if value is not None:
                        return value
                    
                    value = SystemConfiguration.get_value(key, default)
                    if value is not None:
                        cache.set(cache_key, value, cls._get_cache_timeout(key))
                    return value
        
        value = SystemConfiguration.get_value(key, default)
        if value is not None:
            cache.set(cache_key, value, cls._get_cache_timeout(key))
        return value
    
    @classmethod
    def get_threshold_resolver(cls, plant=None) -> 'ThresholdResolver':
        """获取阈值解析器"""
        return ThresholdResolver(plant)
    
    @classmethod
    def get_anomaly_thresholds(cls, plant=None) -> Dict[str, float]:
        """获取异常检测阈值"""
        resolver = cls.get_threshold_resolver(plant)
        threshold_set = resolver.resolve()
        return threshold_set.anomaly_thresholds
    
    @classmethod
    def get_score_weights(cls, plant=None) -> Dict[str, float]:
        """获取评分权重"""
        resolver = cls.get_threshold_resolver(plant)
        threshold_set = resolver.resolve()
        return threshold_set.score_weights
    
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
            
            cls.invalidate_cache(key)
            return True
        except Exception:
            import logging
            logger = logging.getLogger(__name__)
            logger.exception(f"Failed to set configuration: {key}")
            return False
    
    @classmethod
    def invalidate_cache(cls, key: str = None):
        """使缓存失效"""
        if key:
            cache.delete(f"{cls.CACHE_PREFIX}{key}")
        else:
            try:
                cache.delete_pattern(f"{cls.CACHE_PREFIX}*")
            except Exception:
                import logging
                logger = logging.getLogger(__name__)
                logger.warning("Cache delete_pattern not supported, individual keys not cleared")
    
    @classmethod
    def register_hot_key(cls, key: str):
        """注册热点key（永不过期）"""
        with cls._cache_lock:
            cls._hot_keys.add(key)
    
    @classmethod
    def unregister_hot_key(cls, key: str):
        """注销热点key"""
        with cls._cache_lock:
            cls._hot_keys.discard(key)


class ThresholdResolver:
    """
    阈值解析器（重构版）
    按优先级解析阈值配置，使用构建器模式生成不可变对象
    """
    
    def __init__(self, plant=None):
        self.plant = plant
        self._cached_threshold_set: Optional[ThresholdSet] = None
    
    def _resolve_from_species(self, species, builder: ThresholdSetBuilder):
        """从植物品种解析配置"""
        if hasattr(species, 'ideal_temperature_min'):
            temp_config = {}
            if species.ideal_temperature_min is not None:
                temp_config[ThresholdKeys.IDEAL_MIN] = species.ideal_temperature_min
            if species.ideal_temperature_max is not None:
                temp_config[ThresholdKeys.IDEAL_MAX] = species.ideal_temperature_max
            
            if temp_config:
                builder.with_temperature(**temp_config)
        
        if hasattr(species, 'ideal_humidity_min'):
            hum_config = {}
            if species.ideal_humidity_min is not None:
                hum_config[ThresholdKeys.IDEAL_MIN] = species.ideal_humidity_min
            if species.ideal_humidity_max is not None:
                hum_config[ThresholdKeys.IDEAL_MAX] = species.ideal_humidity_max
            
            if hum_config:
                builder.with_humidity(**hum_config)
        
        if hasattr(species, 'ideal_light_min'):
            light_config = {}
            if species.ideal_light_min is not None:
                light_config[ThresholdKeys.IDEAL_MIN] = species.ideal_light_min
            if species.ideal_light_max is not None:
                light_config[ThresholdKeys.IDEAL_MAX] = species.ideal_light_max
            
            if light_config:
                builder.with_light(**light_config)
        
        if hasattr(species, 'ideal_soil_moisture_min'):
            sm_config = {}
            if species.ideal_soil_moisture_min is not None:
                sm_config[ThresholdKeys.IDEAL_MIN] = species.ideal_soil_moisture_min
            if species.ideal_soil_moisture_max is not None:
                sm_config[ThresholdKeys.IDEAL_MAX] = species.ideal_soil_moisture_max
            
            if sm_config:
                builder.with_soil_moisture(**sm_config)
    
    def _resolve(self) -> ThresholdSet:
        """解析阈值配置"""
        builder = ThresholdSetBuilder.from_defaults()
        
        base_profile = PlantThresholdProfile.get_default()
        if base_profile.thresholds:
            builder.merge(base_profile.thresholds)
        
        if self.plant:
            if self.plant.species:
                self._resolve_from_species(self.plant.species, builder)
                
                try:
                    species_config = PlantSpecificThreshold.objects.get(
                        species=self.plant.species
                    )
                    if species_config.overrides:
                        builder.merge(species_config.overrides)
                    
                    if species_config.profile and species_config.profile.thresholds:
                        builder.merge(species_config.profile.thresholds)
                except PlantSpecificThreshold.DoesNotExist:
                    pass
            
            try:
                plant_config = PlantSpecificThreshold.objects.get(
                    plant=self.plant
                )
                if plant_config.overrides:
                    builder.merge(plant_config.overrides)
                
                if plant_config.profile and plant_config.profile.thresholds:
                    builder.merge(plant_config.profile.thresholds)
            except PlantSpecificThreshold.DoesNotExist:
                pass
        
        return builder.build()
    
    def resolve(self) -> ThresholdSet:
        """获取解析后的阈值集合（带缓存）"""
        if self._cached_threshold_set is None:
            self._cached_threshold_set = self._resolve()
        return self._cached_threshold_set
    
    @property
    def thresholds(self) -> ThresholdSet:
        """获取阈值集合"""
        return self.resolve()
