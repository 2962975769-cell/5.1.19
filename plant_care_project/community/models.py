from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

User = get_user_model()


class Tag(models.Model):
    """
    标签模型
    用于分类社区内容
    """
    name = models.CharField(
        max_length=50,
        unique=True,
        verbose_name='标签名称'
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name='标签描述'
    )
    color = models.CharField(
        max_length=20,
        default='#6c5ce7',
        verbose_name='标签颜色'
    )
    use_count = models.IntegerField(
        default=0,
        verbose_name='使用次数'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'tag'
        verbose_name = '标签'
        verbose_name_plural = '标签'
        ordering = ['-use_count', 'name']

    def __str__(self):
        return self.name


class Post(models.Model):
    """
    社区帖子模型
    用于用户分享养护经验、问题求助等
    """
    POST_TYPE_CHOICES = (
        ('experience', '经验分享'),
        ('question', '问题求助'),
        ('showcase', '展示分享'),
        ('tutorial', '教程指南'),
        ('discussion', '讨论交流'),
    )
    
    POST_STATUS_CHOICES = (
        ('draft', '草稿'),
        ('published', '已发布'),
        ('archived', '已归档'),
        ('reported', '被举报'),
    )
    
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='posts',
        verbose_name='作者'
    )
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='posts',
        verbose_name='关联植物'
    )
    
    # 帖子基本信息
    title = models.CharField(
        max_length=200,
        verbose_name='标题'
    )
    content = models.TextField(
        verbose_name='内容'
    )
    post_type = models.CharField(
        max_length=20,
        choices=POST_TYPE_CHOICES,
        default='experience',
        verbose_name='帖子类型'
    )
    status = models.CharField(
        max_length=20,
        choices=POST_STATUS_CHOICES,
        default='published',
        verbose_name='状态'
    )
    
    # 标签
    tags = models.ManyToManyField(
        Tag,
        related_name='posts',
        blank=True,
        verbose_name='标签'
    )
    
    # 图片
    cover_image = models.ImageField(
        upload_to='community/covers/',
        blank=True,
        null=True,
        verbose_name='封面图片'
    )
    
    # 统计信息
    view_count = models.IntegerField(
        default=0,
        verbose_name='浏览量'
    )
    like_count = models.IntegerField(
        default=0,
        verbose_name='点赞数'
    )
    comment_count = models.IntegerField(
        default=0,
        verbose_name='评论数'
    )
    
    # 互动设置
    allow_comments = models.BooleanField(
        default=True,
        verbose_name='允许评论'
    )
    is_pinned = models.BooleanField(
        default=False,
        verbose_name='是否置顶'
    )
    is_featured = models.BooleanField(
        default=False,
        verbose_name='是否精选'
    )
    
    # 关联传感器数据（用于问题求助）
    sensor_data = models.ForeignKey(
        'sensors.SensorData',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='posts',
        verbose_name='关联传感器数据'
    )
    
    # 解决状态（用于问题求助）
    is_resolved = models.BooleanField(
        default=False,
        verbose_name='是否已解决'
    )
    resolved_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='解决时间'
    )
    best_answer = models.ForeignKey(
        'Comment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='best_answer_for',
        verbose_name='最佳答案'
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
    last_comment_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='最后评论时间'
    )

    class Meta:
        db_table = 'post'
        verbose_name = '社区帖子'
        verbose_name_plural = '社区帖子'
        ordering = ['-is_pinned', '-created_at']
        indexes = [
            models.Index(fields=['author', '-created_at']),
            models.Index(fields=['post_type', '-created_at']),
            models.Index(fields=['status', '-created_at']),
        ]

    def __str__(self):
        return f"{self.title} - {self.author.username}"

    def save(self, *args, **kwargs):
        # 更新标签使用计数
        if self.pk is None:
            # 新建帖子
            super().save(*args, **kwargs)
            # 更新标签计数
            for tag in self.tags.all():
                tag.use_count += 1
                tag.save()
        else:
            super().save(*args, **kwargs)

    def increment_view_count(self):
        """增加浏览量"""
        self.view_count += 1
        self.save(update_fields=['view_count'])

    def mark_as_resolved(self, best_answer=None):
        """标记为已解决"""
        self.is_resolved = True
        self.resolved_at = timezone.now()
        if best_answer:
            self.best_answer = best_answer
        self.save()


class Comment(models.Model):
    """
    评论模型
    """
    COMMENT_STATUS_CHOICES = (
        ('published', '已发布'),
        ('reported', '被举报'),
        ('deleted', '已删除'),
    )
    
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='所属帖子'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='评论者'
    )
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='replies',
        verbose_name='父评论'
    )
    reply_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='replied_comments',
        verbose_name='回复对象'
    )
    
    content = models.TextField(
        verbose_name='评论内容'
    )
    status = models.CharField(
        max_length=20,
        choices=COMMENT_STATUS_CHOICES,
        default='published',
        verbose_name='状态'
    )
    
    # 图片
    image = models.ImageField(
        upload_to='community/comments/',
        blank=True,
        null=True,
        verbose_name='评论图片'
    )
    
    # 统计
    like_count = models.IntegerField(
        default=0,
        verbose_name='点赞数'
    )
    
    # 是否为AI回复
    is_ai_reply = models.BooleanField(
        default=False,
        verbose_name='是否为AI回复'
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
        db_table = 'comment'
        verbose_name = '评论'
        verbose_name_plural = '评论'
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['post', '-created_at']),
            models.Index(fields=['author', '-created_at']),
        ]

    def __str__(self):
        return f"评论 by {self.author.username} on {self.post.title[:30]}"


class Like(models.Model):
    """
    点赞模型
    """
    LIKE_TARGET_CHOICES = (
        ('post', '帖子'),
        ('comment', '评论'),
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='likes',
        verbose_name='点赞用户'
    )
    target_type = models.CharField(
        max_length=20,
        choices=LIKE_TARGET_CHOICES,
        verbose_name='目标类型'
    )
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='likes',
        verbose_name='点赞帖子'
    )
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='likes',
        verbose_name='点赞评论'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='点赞时间'
    )

    class Meta:
        db_table = 'like'
        verbose_name = '点赞'
        verbose_name_plural = '点赞'
        unique_together = [
            ['user', 'post'],
            ['user', 'comment'],
        ]
        ordering = ['-created_at']

    def __str__(self):
        if self.post:
            return f"{self.user.username} 点赞了帖子: {self.post.title[:30]}"
        elif self.comment:
            return f"{self.user.username} 点赞了评论"
        return f"{self.user.username} 的点赞"


class Alert(models.Model):
    """
    社区警报模型
    用于分享异常情况，获取社区帮助
    """
    ALERT_LEVEL_CHOICES = (
        ('info', '信息'),
        ('warning', '警告'),
        ('danger', '危险'),
    )
    
    ALERT_TYPE_CHOICES = (
        ('temperature', '温度异常'),
        ('humidity', '湿度异常'),
        ('light', '光照异常'),
        ('soil_moisture', '土壤湿度异常'),
        ('pest', '虫害问题'),
        ('disease', '病害问题'),
        ('growth', '生长问题'),
        ('other', '其他问题'),
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='alerts',
        verbose_name='用户'
    )
    plant = models.ForeignKey(
        'plants.Plant',
        on_delete=models.CASCADE,
        related_name='alerts',
        verbose_name='关联植物'
    )
    
    # 警报信息
    alert_type = models.CharField(
        max_length=20,
        choices=ALERT_TYPE_CHOICES,
        verbose_name='警报类型'
    )
    alert_level = models.CharField(
        max_length=20,
        choices=ALERT_LEVEL_CHOICES,
        default='warning',
        verbose_name='警报级别'
    )
    title = models.CharField(
        max_length=200,
        verbose_name='警报标题'
    )
    description = models.TextField(
        verbose_name='详细描述'
    )
    
    # 关联数据
    sensor_data = models.ForeignKey(
        'sensors.SensorData',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='关联传感器数据'
    )
    health_prediction = models.ForeignKey(
        'ai_module.HealthPrediction',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='关联健康预测'
    )
    anomaly_detection = models.ForeignKey(
        'ai_module.AnomalyDetection',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='关联异常检测'
    )
    
    # 图片
    images = models.JSONField(
        default=list,
        verbose_name='图片列表'
    )
    
    # 状态
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否活跃'
    )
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
        verbose_name='解决说明'
    )
    
    # 社区互动
    view_count = models.IntegerField(
        default=0,
        verbose_name='浏览量'
    )
    help_count = models.IntegerField(
        default=0,
        verbose_name='获得帮助数'
    )
    comment_count = models.IntegerField(
        default=0,
        verbose_name='评论数'
    )
    
    # 是否公开到社区
    is_public = models.BooleanField(
        default=True,
        verbose_name='是否公开到社区'
    )
    
    # AI诊断结果
    ai_diagnosis = models.TextField(
        blank=True,
        null=True,
        verbose_name='AI诊断结果'
    )
    ai_recommendations = models.JSONField(
        default=list,
        verbose_name='AI建议'
    )
    
    # 专家建议
    expert_advice = models.TextField(
        blank=True,
        null=True,
        verbose_name='专家建议'
    )
    expert = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expert_advice_given',
        verbose_name='提供建议的专家'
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
        db_table = 'alert'
        verbose_name = '社区警报'
        verbose_name_plural = '社区警报'
        ordering = ['-is_active', '-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['plant', '-created_at']),
            models.Index(fields=['is_public', '-created_at']),
        ]

    def __str__(self):
        return f"{self.get_alert_type_display()} - {self.title}"

    def mark_as_resolved(self, notes=''):
        """标记为已解决"""
        self.is_resolved = True
        self.is_active = False
        self.resolved_at = timezone.now()
        self.resolution_notes = notes
        self.save()


class Bookmark(models.Model):
    """
    收藏模型
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='bookmarks',
        verbose_name='用户'
    )
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='bookmarks',
        verbose_name='收藏的帖子'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='收藏时间'
    )

    class Meta:
        db_table = 'bookmark'
        verbose_name = '收藏'
        verbose_name_plural = '收藏'
        unique_together = ['user', 'post']
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} 收藏了: {self.post.title[:30]}"


class Follow(models.Model):
    """
    关注模型
    """
    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following',
        verbose_name='关注者'
    )
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='followers',
        verbose_name='被关注者'
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='关注时间'
    )

    class Meta:
        db_table = 'follow'
        verbose_name = '关注'
        verbose_name_plural = '关注'
        unique_together = ['follower', 'following']
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.follower.username} 关注了 {self.following.username}"


class Notification(models.Model):
    """
    通知模型
    """
    NOTIFICATION_TYPE_CHOICES = (
        ('like', '点赞'),
        ('comment', '评论'),
        ('follow', '关注'),
        ('alert_help', '警报帮助'),
        ('expert_reply', '专家回复'),
        ('ai_diagnosis', 'AI诊断'),
        ('system', '系统通知'),
    )
    
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='接收者'
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_notifications',
        verbose_name='发送者'
    )
    
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPE_CHOICES,
        verbose_name='通知类型'
    )
    title = models.CharField(
        max_length=200,
        verbose_name='通知标题'
    )
    message = models.TextField(
        verbose_name='通知内容'
    )
    
    # 关联数据
    post = models.ForeignKey(
        Post,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='关联帖子'
    )
    comment = models.ForeignKey(
        Comment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='关联评论'
    )
    alert = models.ForeignKey(
        Alert,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='关联警报'
    )
    
    # 状态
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
        db_index=True,
        verbose_name='创建时间'
    )

    class Meta:
        db_table = 'notification'
        verbose_name = '通知'
        verbose_name_plural = '通知'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', '-created_at']),
            models.Index(fields=['recipient', 'is_read']),
        ]

    def __str__(self):
        return f"通知: {self.title} - {self.recipient.username}"

    def mark_as_read(self):
        """标记为已读"""
        self.is_read = True
        self.read_at = timezone.now()
        self.save()
