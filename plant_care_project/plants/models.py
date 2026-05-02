from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

User = get_user_model()


class PlantSpecies(models.Model):
    """
    植物品种模型
    """
    name = models.CharField(
        max_length=100,
        verbose_name='品种名称'
    )
    scientific_name = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name='学名'
    )
    category = models.CharField(
        max_length=50,
        choices=(
            ('indoor', '室内植物'),
            ('outdoor', '室外植物'),
            ('succulent', '多肉植物'),
            ('flower', '花卉'),
            ('vegetable', '蔬菜'),
            ('fruit', '果树'),
            ('herb', '香草'),
            ('other', '其他'),
        ),
        default='indoor',
        verbose_name='植物类别'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='品种描述'
    )
    image = models.ImageField(
        upload_to='plant_species/',
        blank=True,
        null=True,
        verbose_name='品种图片'
    )
    
    # 理想环境参数
    ideal_temperature_min = models.FloatField(
        default=15.0,
        verbose_name='理想最低温度(°C)'
    )
    ideal_temperature_max = models.FloatField(
        default=25.0,
        verbose_name='理想最高温度(°C)'
    )
    ideal_humidity_min = models.FloatField(
        default=40.0,
        verbose_name='理想最低湿度(%)'
    )
    ideal_humidity_max = models.FloatField(
        default=70.0,
        verbose_name='理想最高湿度(%)'
    )
    ideal_light_min = models.FloatField(
        default=1000.0,
        verbose_name='理想最低光照(lux)'
    )
    ideal_light_max = models.FloatField(
        default=10000.0,
        verbose_name='理想最高光照(lux)'
    )
    ideal_soil_moisture_min = models.FloatField(
        default=30.0,
        verbose_name='理想最低土壤湿度(%)'
    )
    ideal_soil_moisture_max = models.FloatField(
        default=60.0,
        verbose_name='理想最高土壤湿度(%)'
    )
    
    # 养护建议
    water_frequency = models.CharField(
        max_length=100,
        default='每周2-3次',
        verbose_name='浇水频率'
    )
    sunlight_requirement = models.CharField(
        max_length=100,
        default='散射光',
        verbose_name='光照需求'
    )
    fertilizer_schedule = models.CharField(
        max_length=100,
        default='每月1次',
        verbose_name='施肥周期'
    )
    
    # 常见问题
    common_problems = models.TextField(
        blank=True,
        null=True,
        verbose_name='常见问题'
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
        db_table = 'plant_species'
        verbose_name = '植物品种'
        verbose_name_plural = '植物品种'
        ordering = ['name']

    def __str__(self):
        return self.name


class Plant(models.Model):
    """
    用户植物档案模型
    """
    HEALTH_STATUS_CHOICES = (
        ('excellent', '优秀'),
        ('good', '良好'),
        ('fair', '一般'),
        ('poor', '较差'),
        ('critical', '危险'),
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='plants',
        verbose_name='所属用户'
    )
    species = models.ForeignKey(
        PlantSpecies,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='plants',
        verbose_name='植物品种'
    )
    name = models.CharField(
        max_length=100,
        verbose_name='植物名称'
    )
    nickname = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name='昵称'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='描述'
    )
    image = models.ImageField(
        upload_to='plants/',
        blank=True,
        null=True,
        verbose_name='植物图片'
    )
    
    # 种植信息
    acquisition_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='获取日期'
    )
    location = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name='摆放位置'
    )
    pot_size = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name='花盆尺寸'
    )
    soil_type = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name='土壤类型'
    )
    
    # 健康状态
    health_status = models.CharField(
        max_length=20,
        choices=HEALTH_STATUS_CHOICES,
        default='good',
        verbose_name='健康状态'
    )
    health_score = models.FloatField(
        default=80.0,
        verbose_name='健康评分(0-100)'
    )
    last_health_check = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='上次健康检查时间'
    )
    
    # 传感器关联
    has_sensor = models.BooleanField(
        default=False,
        verbose_name='是否绑定传感器'
    )
    
    # 养护记录
    last_watered = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='上次浇水时间'
    )
    last_fertilized = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='上次施肥时间'
    )
    last_repotted = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='上次换盆时间'
    )
    
    # 状态标记
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否活跃'
    )
    notes = models.TextField(
        blank=True,
        null=True,
        verbose_name='备注'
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
        db_table = 'plant'
        verbose_name = '植物档案'
        verbose_name_plural = '植物档案'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def get_full_name(self):
        """获取植物完整名称"""
        if self.nickname:
            return f"{self.nickname} ({self.name})"
        return self.name

    def update_health_score(self, new_score):
        """更新健康评分并确定健康状态"""
        self.health_score = max(0, min(100, new_score))
        
        if self.health_score >= 90:
            self.health_status = 'excellent'
        elif self.health_score >= 70:
            self.health_status = 'good'
        elif self.health_score >= 50:
            self.health_status = 'fair'
        elif self.health_score >= 30:
            self.health_status = 'poor'
        else:
            self.health_status = 'critical'
        
        self.save()


class CareLog(models.Model):
    """
    养护日志模型
    """
    CARE_TYPE_CHOICES = (
        ('water', '浇水'),
        ('fertilize', '施肥'),
        ('prune', '修剪'),
        ('repot', '换盆'),
        ('spray', '喷洒'),
        ('other', '其他'),
    )
    
    plant = models.ForeignKey(
        Plant,
        on_delete=models.CASCADE,
        related_name='care_logs',
        verbose_name='所属植物'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='care_logs',
        verbose_name='操作人'
    )
    care_type = models.CharField(
        max_length=20,
        choices=CARE_TYPE_CHOICES,
        default='water',
        verbose_name='养护类型'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='详细描述'
    )
    quantity = models.FloatField(
        blank=True,
        null=True,
        verbose_name='用量'
    )
    unit = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        verbose_name='单位'
    )
    image = models.ImageField(
        upload_to='care_logs/',
        blank=True,
        null=True,
        verbose_name='养护图片'
    )
    notes = models.TextField(
        blank=True,
        null=True,
        verbose_name='备注'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'care_log'
        verbose_name = '养护日志'
        verbose_name_plural = '养护日志'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.plant.name} - {self.get_care_type_display()} - {self.created_at.strftime('%Y-%m-%d')}"


class GrowthRecord(models.Model):
    """
    生长记录模型
    """
    plant = models.ForeignKey(
        Plant,
        on_delete=models.CASCADE,
        related_name='growth_records',
        verbose_name='所属植物'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='growth_records',
        verbose_name='记录人'
    )
    
    # 生长参数
    height = models.FloatField(
        blank=True,
        null=True,
        verbose_name='高度(cm)'
    )
    width = models.FloatField(
        blank=True,
        null=True,
        verbose_name='宽度(cm)'
    )
    leaf_count = models.IntegerField(
        blank=True,
        null=True,
        verbose_name='叶片数量'
    )
    stem_diameter = models.FloatField(
        blank=True,
        null=True,
        verbose_name='茎干直径(cm)'
    )
    
    # 状态
    has_new_growth = models.BooleanField(
        default=False,
        verbose_name='是否有新生长'
    )
    is_flowering = models.BooleanField(
        default=False,
        verbose_name='是否开花'
    )
    
    image = models.ImageField(
        upload_to='growth_records/',
        blank=True,
        null=True,
        verbose_name='生长图片'
    )
    notes = models.TextField(
        blank=True,
        null=True,
        verbose_name='备注'
    )
    
    record_date = models.DateField(
        verbose_name='记录日期'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'growth_record'
        verbose_name = '生长记录'
        verbose_name_plural = '生长记录'
        ordering = ['-record_date']

    def __str__(self):
        return f"{self.plant.name} - 生长记录 - {self.record_date}"
