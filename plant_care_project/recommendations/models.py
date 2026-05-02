from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

User = get_user_model()


class CareRecommendation(models.Model):
    """
    养护建议模型
    存储针对植物的个性化养护建议
    """
    RECOMMENDATION_TYPE_CHOICES = (
        ('watering', '浇水建议'),
        ('lighting', '光照建议'),
        ('temperature', '温度建议'),
        ('humidity', '湿度建议'),
        ('fertilizing', '施肥建议'),
        ('pruning', '修剪建议'),
        ('repotting', '换盆建议'),
        ('pest_control', '病虫害防治'),
        ('general', '综合建议'),
        ('alert', '警报提醒'),
    )
    
    PRIORITY_CHOICES = (
        ('critical', '紧急'),
        ('high', '高优先级'),
        ('medium', '中优先级'),
        ('low', '低优先级'),
        ('info', '信息'),
    )
    
    STATUS_CHOICES = (
        ('pending', '待处理'),
        ('in_progress', '处理中'),
        ('completed', '已完成'),
        ('dismissed', '已忽略'),
    )
    
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='recommendations',
        verbose_name='关联植物'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='recommendations',
        verbose_name='所属用户'
    )
    
    # 建议基本信息
    recommendation_type = models.CharField(
        max_length=20,
        choices=RECOMMENDATION_TYPE_CHOICES,
        default='general',
        verbose_name='建议类型'
    )
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default='medium',
        verbose_name='优先级'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='状态'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否活跃'
    )
    
    # 建议内容
    title = models.CharField(
        max_length=200,
        verbose_name='建议标题'
    )
    description = models.TextField(
        verbose_name='详细描述'
    )
    action_items = models.JSONField(
        default=list,
        verbose_name='行动项列表'
    )
    
    # 触发原因
    trigger_reason = models.TextField(
        blank=True,
        null=True,
        verbose_name='触发原因'
    )
    trigger_data = models.JSONField(
        default=dict,
        verbose_name='触发数据'
    )
    
    # 关联数据
    sensor_data = models.ForeignKey(
        'sensors.SensorData',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recommendations',
        verbose_name='关联传感器数据'
    )
    health_prediction = models.ForeignKey(
        'ai_module.HealthPrediction',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recommendations',
        verbose_name='关联健康预测'
    )
    alert = models.ForeignKey(
        'sensors.SensorAlert',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recommendations',
        verbose_name='关联传感器警报'
    )
    
    # 用户反馈
    user_action = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name='用户操作'
    )
    user_notes = models.TextField(
        blank=True,
        null=True,
        verbose_name='用户备注'
    )
    
    # 时间信息
    scheduled_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='建议执行日期'
    )
    due_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='截止日期'
    )
    completed_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='完成时间'
    )
    
    # 推送状态
    is_pushed = models.BooleanField(
        default=False,
        verbose_name='是否已推送'
    )
    pushed_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='推送时间'
    )
    
    # 统计
    view_count = models.IntegerField(
        default=0,
        verbose_name='查看次数'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name='创建时间'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='更新时间'
    )

    class Meta:
        db_table = 'care_recommendation'
        verbose_name = '养护建议'
        verbose_name_plural = '养护建议'
        ordering = ['-priority', '-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['plant', '-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['is_active', '-created_at']),
        ]

    def __str__(self):
        return f"{self.get_recommendation_type_display()} - {self.title}"

    def mark_as_completed(self, notes=''):
        """标记为已完成"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.is_active = False
        if notes:
            self.user_notes = notes
        self.save()

    def mark_as_dismissed(self):
        """标记为已忽略"""
        self.status = 'dismissed'
        self.is_active = False
        self.save()

    def increment_view_count(self):
        """增加查看次数"""
        self.view_count += 1
        self.save(update_fields=['view_count'])


class RecommendationRule(models.Model):
    """
    建议规则模型
    定义生成养护建议的规则
    """
    RULE_TYPE_CHOICES = (
        ('threshold', '阈值规则'),
        ('trend', '趋势规则'),
        ('pattern', '模式规则'),
        ('schedule', '定期规则'),
        ('condition', '条件组合规则'),
    )
    
    TARGET_PARAMETER_CHOICES = (
        ('temperature', '温度'),
        ('humidity', '湿度'),
        ('light_intensity', '光照'),
        ('soil_moisture', '土壤湿度'),
        ('soil_ph', '土壤PH'),
        ('health_score', '健康评分'),
        ('growth_rate', '生长速率'),
    )
    
    name = models.CharField(
        max_length=100,
        verbose_name='规则名称'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='规则描述'
    )
    rule_type = models.CharField(
        max_length=20,
        choices=RULE_TYPE_CHOICES,
        default='threshold',
        verbose_name='规则类型'
    )
    target_parameter = models.CharField(
        max_length=30,
        choices=TARGET_PARAMETER_CHOICES,
        verbose_name='目标参数'
    )
    
    # 规则条件
    conditions = models.JSONField(
        default=dict,
        verbose_name='规则条件'
    )
    
    # 建议模板
    recommendation_template = models.JSONField(
        default=dict,
        verbose_name='建议模板'
    )
    
    # 规则配置
    priority = models.CharField(
        max_length=20,
        choices=CareRecommendation.PRIORITY_CHOICES,
        default='medium',
        verbose_name='默认优先级'
    )
    recommendation_type = models.CharField(
        max_length=20,
        choices=CareRecommendation.RECOMMENDATION_TYPE_CHOICES,
        default='general',
        verbose_name='建议类型'
    )
    
    # 状态
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    
    # 统计
    trigger_count = models.IntegerField(
        default=0,
        verbose_name='触发次数'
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
        db_table = 'recommendation_rule'
        verbose_name = '建议规则'
        verbose_name_plural = '建议规则'
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class UserPreference(models.Model):
    """
    用户偏好设置模型
    存储用户的养护偏好和推送设置
    """
    NOTIFICATION_FREQUENCY_CHOICES = (
        ('realtime', '实时推送'),
        ('daily', '每日汇总'),
        ('weekly', '每周汇总'),
        ('never', '从不推送'),
    )
    
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='preferences',
        verbose_name='关联用户'
    )
    
    # 推送设置
    notification_frequency = models.CharField(
        max_length=20,
        choices=NOTIFICATION_FREQUENCY_CHOICES,
        default='daily',
        verbose_name='通知频率'
    )
    
    # 建议类型偏好
    enabled_recommendation_types = models.JSONField(
        default=list,
        verbose_name='启用的建议类型'
    )
    
    # 优先级过滤
    min_priority = models.CharField(
        max_length=20,
        choices=CareRecommendation.PRIORITY_CHOICES,
        default='medium',
        verbose_name='最低优先级'
    )
    
    # 养护习惯
    watering_preference = models.CharField(
        max_length=50,
        choices=(
            ('morning', '早晨浇水'),
            ('evening', '傍晚浇水'),
            ('flexible', '灵活安排'),
        ),
        default='flexible',
        verbose_name='浇水偏好'
    )
    
    fertilizing_schedule = models.CharField(
        max_length=50,
        choices=(
            ('weekly', '每周'),
            ('biweekly', '每两周'),
            ('monthly', '每月'),
            ('seasonal', '按季节'),
        ),
        default='monthly',
        verbose_name='施肥周期偏好'
    )
    
    # 经验等级
    experience_level = models.CharField(
        max_length=20,
        choices=(
            ('beginner', '新手'),
            ('intermediate', '有经验'),
            ('expert', '专家'),
        ),
        default='beginner',
        verbose_name='养护经验'
    )
    
    # 通知渠道
    enable_in_app = models.BooleanField(
        default=True,
        verbose_name='启用站内通知'
    )
    enable_email = models.BooleanField(
        default=False,
        verbose_name='启用邮件通知'
    )
    enable_sms = models.BooleanField(
        default=False,
        verbose_name='启用短信通知'
    )
    
    # 静默时间段
    quiet_hours_start = models.TimeField(
        default='22:00',
        verbose_name='静默开始时间'
    )
    quiet_hours_end = models.TimeField(
        default='07:00',
        verbose_name='静默结束时间'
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
        db_table = 'user_preference'
        verbose_name = '用户偏好'
        verbose_name_plural = '用户偏好'

    def __str__(self):
        return f"{self.user.username} 的偏好设置"


class RecommendationFeedback(models.Model):
    """
    建议反馈模型
    用户对养护建议的反馈
    """
    FEEDBACK_TYPE_CHOICES = (
        ('helpful', '有帮助'),
        ('not_helpful', '没有帮助'),
        ('already_done', '已经做了'),
        ('not_applicable', '不适用'),
    )
    
    recommendation = models.ForeignKey(
        CareRecommendation,
        on_delete=models.CASCADE,
        related_name='feedbacks',
        verbose_name='关联建议'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='recommendation_feedbacks',
        verbose_name='反馈用户'
    )
    
    feedback_type = models.CharField(
        max_length=20,
        choices=FEEDBACK_TYPE_CHOICES,
        verbose_name='反馈类型'
    )
    rating = models.IntegerField(
        default=3,
        verbose_name='评分(1-5)'
    )
    comment = models.TextField(
        blank=True,
        null=True,
        verbose_name='反馈评论'
    )
    
    # 执行情况
    was_executed = models.BooleanField(
        default=False,
        verbose_name='是否执行'
    )
    execution_result = models.TextField(
        blank=True,
        null=True,
        verbose_name='执行结果'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'recommendation_feedback'
        verbose_name = '建议反馈'
        verbose_name_plural = '建议反馈'
        unique_together = ['recommendation', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} 对建议 {self.recommendation.id} 的反馈"


class DailySummary(models.Model):
    """
    每日汇总模型
    存储每日推送的养护建议汇总
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='daily_summaries',
        verbose_name='所属用户'
    )
    
    summary_date = models.DateField(
        db_index=True,
        verbose_name='汇总日期'
    )
    
    # 统计信息
    total_recommendations = models.IntegerField(
        default=0,
        verbose_name='总建议数'
    )
    critical_count = models.IntegerField(
        default=0,
        verbose_name='紧急建议数'
    )
    high_count = models.IntegerField(
        default=0,
        verbose_name='高优先级建议数'
    )
    medium_count = models.IntegerField(
        default=0,
        verbose_name='中优先级建议数'
    )
    low_count = models.IntegerField(
        default=0,
        verbose_name='低优先级建议数'
    )
    
    # 建议类型分布
    type_distribution = models.JSONField(
        default=dict,
        verbose_name='类型分布'
    )
    
    # 汇总内容
    summary_content = models.TextField(
        verbose_name='汇总内容'
    )
    recommendation_ids = models.JSONField(
        default=list,
        verbose_name='建议ID列表'
    )
    
    # 推送状态
    is_pushed = models.BooleanField(
        default=False,
        verbose_name='是否已推送'
    )
    pushed_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='推送时间'
    )
    is_read = models.BooleanField(
        default=False,
        verbose_name='是否已读'
    )
    read_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='阅读时间'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'daily_summary'
        verbose_name = '每日汇总'
        verbose_name_plural = '每日汇总'
        unique_together = ['user', 'summary_date']
        ordering = ['-summary_date']
        indexes = [
            models.Index(fields=['user', '-summary_date']),
            models.Index(fields=['summary_date']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.summary_date.strftime('%Y-%m-%d')} 汇总"
