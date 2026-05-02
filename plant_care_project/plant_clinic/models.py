from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

User = get_user_model()


class Symptom(models.Model):
    """
    症状模型
    存储植物常见症状信息
    """
    SYMPTOM_CATEGORY_CHOICES = (
        ('leaf', '叶片症状'),
        ('stem', '茎干症状'),
        ('root', '根部症状'),
        ('flower', '花朵症状'),
        ('fruit', '果实症状'),
        ('whole', '整株症状'),
        ('environment', '环境相关'),
    )
    
    name = models.CharField(
        max_length=100,
        verbose_name='症状名称'
    )
    category = models.CharField(
        max_length=20,
        choices=SYMPTOM_CATEGORY_CHOICES,
        verbose_name='症状类别'
    )
    description = models.TextField(
        verbose_name='症状描述'
    )
    visual_cues = models.TextField(
        blank=True,
        null=True,
        verbose_name='视觉特征'
    )
    
    # 可能的原因
    possible_causes = models.JSONField(
        default=list,
        verbose_name='可能原因列表'
    )
    
    # 关联的病害
    related_diseases = models.ManyToManyField(
        'Disease',
        related_name='symptoms',
        blank=True,
        verbose_name='关联病害'
    )
    
    # 环境相关
    related_environment_factors = models.JSONField(
        default=list,
        verbose_name='相关环境因子'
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
        db_table = 'symptom'
        verbose_name = '症状'
        verbose_name_plural = '症状'
        ordering = ['category', 'name']

    def __str__(self):
        return f"{self.get_category_display()} - {self.name}"


class Disease(models.Model):
    """
    病害模型
    存储植物病害信息
    """
    DISEASE_TYPE_CHOICES = (
        ('fungal', '真菌病害'),
        ('bacterial', '细菌病害'),
        ('viral', '病毒病害'),
        ('nematode', '线虫病害'),
        ('pest', '虫害'),
        ('nutritional', '营养缺乏'),
        ('environmental', '环境胁迫'),
        ('other', '其他'),
    )
    
    SEVERITY_LEVEL_CHOICES = (
        ('mild', '轻度'),
        ('moderate', '中度'),
        ('severe', '严重'),
        ('critical', '危重'),
    )
    
    name = models.CharField(
        max_length=100,
        verbose_name='病害名称'
    )
    scientific_name = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name='学名'
    )
    disease_type = models.CharField(
        max_length=20,
        choices=DISEASE_TYPE_CHOICES,
        verbose_name='病害类型'
    )
    default_severity = models.CharField(
        max_length=20,
        choices=SEVERITY_LEVEL_CHOICES,
        default='moderate',
        verbose_name='默认严重程度'
    )
    
    # 描述信息
    description = models.TextField(
        verbose_name='病害描述'
    )
    symptoms_description = models.TextField(
        blank=True,
        null=True,
        verbose_name='症状描述'
    )
    spread_mechanism = models.TextField(
        blank=True,
        null=True,
        verbose_name='传播方式'
    )
    
    # 环境诱因
    environmental_triggers = models.JSONField(
        default=list,
        verbose_name='环境诱因'
    )
    ideal_conditions = models.JSONField(
        default=dict,
        verbose_name='病害易发环境条件'
    )
    
    # 防治方法
    prevention_methods = models.TextField(
        blank=True,
        null=True,
        verbose_name='预防方法'
    )
    treatment_methods = models.JSONField(
        default=list,
        verbose_name='治疗方法列表'
    )
    recommended_products = models.JSONField(
        default=list,
        verbose_name='推荐产品'
    )
    
    # 适用植物
    affected_plants = models.ManyToManyField(
        'plants.PlantSpecies',
        related_name='diseases',
        blank=True,
        verbose_name='易感植物'
    )
    
    # 图片
    example_images = models.JSONField(
        default=list,
        verbose_name='示例图片列表'
    )
    
    # 统计
    diagnosis_count = models.IntegerField(
        default=0,
        verbose_name='诊断次数'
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
        db_table = 'disease'
        verbose_name = '病害'
        verbose_name_plural = '病害'
        ordering = ['disease_type', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_disease_type_display()})"


class Diagnosis(models.Model):
    """
    诊断记录模型
    存储AI诊断和专家诊断的记录
    """
    DIAGNOSIS_TYPE_CHOICES = (
        ('ai', 'AI诊断'),
        ('expert', '专家诊断'),
        ('community', '社区诊断'),
        ('combined', '综合诊断'),
    )
    
    DIAGNOSIS_STATUS_CHOICES = (
        ('pending', '待确认'),
        ('confirmed', '已确认'),
        ('revised', '已修正'),
        ('resolved', '已解决'),
    )
    
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='diagnoses',
        verbose_name='关联植物'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='diagnoses',
        verbose_name='提交用户'
    )
    
    # 诊断信息
    diagnosis_type = models.CharField(
        max_length=20,
        choices=DIAGNOSIS_TYPE_CHOICES,
        default='ai',
        verbose_name='诊断类型'
    )
    status = models.CharField(
        max_length=20,
        choices=DIAGNOSIS_STATUS_CHOICES,
        default='pending',
        verbose_name='诊断状态'
    )
    
    # 诊断结果
    primary_disease = models.ForeignKey(
        Disease,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='primary_diagnoses',
        verbose_name='主要诊断病害'
    )
    secondary_diseases = models.ManyToManyField(
        Disease,
        related_name='secondary_diagnoses',
        blank=True,
        verbose_name='次要诊断病害'
    )
    
    # 症状信息
    symptoms = models.ManyToManyField(
        Symptom,
        related_name='diagnoses',
        blank=True,
        verbose_name='表现症状'
    )
    symptoms_description = models.TextField(
        blank=True,
        null=True,
        verbose_name='症状描述'
    )
    
    # 环境数据
    sensor_data = models.ForeignKey(
        'sensors.SensorData',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='diagnoses',
        verbose_name='关联传感器数据'
    )
    environment_data = models.JSONField(
        default=dict,
        verbose_name='环境数据快照'
    )
    
    # 图片
    images = models.JSONField(
        default=list,
        verbose_name='图片列表'
    )
    
    # AI诊断详情
    ai_confidence = models.FloatField(
        default=0.0,
        verbose_name='AI诊断置信度'
    )
    ai_diagnosis_details = models.JSONField(
        default=dict,
        verbose_name='AI诊断详情'
    )
    ai_possible_diseases = models.JSONField(
        default=list,
        verbose_name='AI可能病害列表（带概率）'
    )
    
    # 诊断和建议
    diagnosis = models.TextField(
        verbose_name='诊断结果'
    )
    recommendations = models.JSONField(
        default=list,
        verbose_name='建议措施列表'
    )
    severity = models.CharField(
        max_length=20,
        choices=Disease.SEVERITY_LEVEL_CHOICES,
        default='moderate',
        verbose_name='严重程度'
    )
    
    # 专家信息
    expert = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expert_diagnoses',
        verbose_name='诊断专家'
    )
    expert_comments = models.TextField(
        blank=True,
        null=True,
        verbose_name='专家备注'
    )
    
    # 关联警报
    alert = models.ForeignKey(
        'community.Alert',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='diagnoses',
        verbose_name='关联警报'
    )
    
    # 时间信息
    diagnosed_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='诊断时间'
    )
    confirmed_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='确认时间'
    )
    resolved_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='解决时间'
    )
    
    # 互动统计
    helpful_count = models.IntegerField(
        default=0,
        verbose_name='认为有帮助的人数'
    )
    comment_count = models.IntegerField(
        default=0,
        verbose_name='评论数'
    )

    class Meta:
        db_table = 'diagnosis'
        verbose_name = '诊断记录'
        verbose_name_plural = '诊断记录'
        ordering = ['-diagnosed_at']
        indexes = [
            models.Index(fields=['plant', '-diagnosed_at']),
            models.Index(fields=['user', '-diagnosed_at']),
            models.Index(fields=['status', '-diagnosed_at']),
        ]

    def __str__(self):
        return f"诊断记录 - {self.plant.name} - {self.diagnosed_at.strftime('%Y-%m-%d')}"

    def confirm(self):
        """确认诊断"""
        self.status = 'confirmed'
        self.confirmed_at = timezone.now()
        self.save()
        
        # 增加病害诊断计数
        if self.primary_disease:
            self.primary_disease.diagnosis_count += 1
            self.primary_disease.save()

    def resolve(self):
        """标记为已解决"""
        self.status = 'resolved'
        self.resolved_at = timezone.now()
        self.save()


class DiagnosisComment(models.Model):
    """
    诊断评论模型
    用于社区对诊断的讨论和补充
    """
    diagnosis = models.ForeignKey(
        Diagnosis,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='关联诊断'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='diagnosis_comments',
        verbose_name='评论者'
    )
    
    content = models.TextField(
        verbose_name='评论内容'
    )
    
    # 是否为专家评论
    is_expert_comment = models.BooleanField(
        default=False,
        verbose_name='是否为专家评论'
    )
    
    # 点赞数
    like_count = models.IntegerField(
        default=0,
        verbose_name='点赞数'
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
        db_table = 'diagnosis_comment'
        verbose_name = '诊断评论'
        verbose_name_plural = '诊断评论'
        ordering = ['created_at']

    def __str__(self):
        return f"评论 by {self.user.username} on 诊断 {self.diagnosis.id}"


class TreatmentPlan(models.Model):
    """
    治疗方案模型
    存储针对诊断的详细治疗方案
    """
    TREATMENT_STATUS_CHOICES = (
        ('planned', '计划中'),
        ('in_progress', '进行中'),
        ('completed', '已完成'),
        ('abandoned', '已放弃'),
    )
    
    diagnosis = models.ForeignKey(
        Diagnosis,
        on_delete=models.CASCADE,
        related_name='treatment_plans',
        verbose_name='关联诊断'
    )
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='treatment_plans',
        verbose_name='关联植物'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='treatment_plans',
        verbose_name='用户'
    )
    
    # 方案信息
    title = models.CharField(
        max_length=200,
        verbose_name='方案标题'
    )
    description = models.TextField(
        verbose_name='方案描述'
    )
    
    # 状态
    status = models.CharField(
        max_length=20,
        choices=TREATMENT_STATUS_CHOICES,
        default='planned',
        verbose_name='状态'
    )
    
    # 时间安排
    start_date = models.DateField(
        verbose_name='开始日期'
    )
    estimated_end_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='预计结束日期'
    )
    actual_end_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='实际结束日期'
    )
    
    # 治疗步骤
    treatment_steps = models.JSONField(
        default=list,
        verbose_name='治疗步骤列表'
    )
    
    # 所需材料
    required_materials = models.JSONField(
        default=list,
        verbose_name='所需材料列表'
    )
    
    # 预期效果
    expected_outcome = models.TextField(
        blank=True,
        null=True,
        verbose_name='预期效果'
    )
    
    # 实际效果
    actual_outcome = models.TextField(
        blank=True,
        null=True,
        verbose_name='实际效果'
    )
    
    # 检查点
    checkpoints = models.JSONField(
        default=list,
        verbose_name='检查点列表'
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
        db_table = 'treatment_plan'
        verbose_name = '治疗方案'
        verbose_name_plural = '治疗方案'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.plant.name}"


class ExpertProfile(models.Model):
    """
    专家资料模型
    存储专家用户的额外信息
    """
    EXPERT_CATEGORY_CHOICES = (
        ('botanist', '植物学家'),
        ('horticulturist', '园艺师'),
        ('agronomist', '农学家'),
        ('pathologist', '植物病理学家'),
        ('entomologist', '昆虫学家'),
        ('experienced', '资深爱好者'),
    )
    
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='expert_profile',
        verbose_name='关联用户'
    )
    
    # 专家信息
    category = models.CharField(
        max_length=20,
        choices=EXPERT_CATEGORY_CHOICES,
        verbose_name='专家类别'
    )
    title = models.CharField(
        max_length=100,
        verbose_name='职称/头衔'
    )
    bio = models.TextField(
        verbose_name='个人简介'
    )
    
    # 专业领域
    specialties = models.JSONField(
        default=list,
        verbose_name='专业领域'
    )
    
    # 经验和资质
    years_of_experience = models.IntegerField(
        default=0,
        verbose_name='从业年数'
    )
    certifications = models.JSONField(
        default=list,
        verbose_name='资质证书列表'
    )
    
    # 统计
    diagnosis_count = models.IntegerField(
        default=0,
        verbose_name='诊断次数'
    )
    helpful_count = models.IntegerField(
        default=0,
        verbose_name='帮助次数'
    )
    rating = models.FloatField(
        default=0.0,
        verbose_name='评分'
    )
    
    # 状态
    is_verified = models.BooleanField(
        default=False,
        verbose_name='是否已认证'
    )
    is_available = models.BooleanField(
        default=True,
        verbose_name='是否可咨询'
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
        db_table = 'expert_profile'
        verbose_name = '专家资料'
        verbose_name_plural = '专家资料'

    def __str__(self):
        return f"{self.user.username} - {self.get_category_display()}"


class DiagnosisFeedback(models.Model):
    """
    诊断反馈模型
    用户对诊断的反馈
    """
    diagnosis = models.ForeignKey(
        Diagnosis,
        on_delete=models.CASCADE,
        related_name='feedbacks',
        verbose_name='关联诊断'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='diagnosis_feedbacks',
        verbose_name='反馈用户'
    )
    
    # 反馈内容
    is_helpful = models.BooleanField(
        default=False,
        verbose_name='是否有帮助'
    )
    rating = models.IntegerField(
        default=0,
        verbose_name='评分(1-5)'
    )
    comment = models.TextField(
        blank=True,
        null=True,
        verbose_name='反馈评论'
    )
    
    # 实际结果
    actual_outcome = models.TextField(
        blank=True,
        null=True,
        verbose_name='实际结果'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'diagnosis_feedback'
        verbose_name = '诊断反馈'
        verbose_name_plural = '诊断反馈'
        unique_together = ['diagnosis', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f"反馈 - 诊断 {self.diagnosis.id} - {self.user.username}"
