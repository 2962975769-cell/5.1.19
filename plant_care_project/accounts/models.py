from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _


class UserProfile(AbstractUser):
    """
    扩展用户模型，添加额外的用户信息字段
    """
    GENDER_CHOICES = (
        ('M', '男'),
        ('F', '女'),
        ('O', '其他'),
    )
    
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        verbose_name='头像'
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        verbose_name='手机号'
    )
    bio = models.TextField(
        max_length=500,
        blank=True,
        null=True,
        verbose_name='个人简介'
    )
    gender = models.CharField(
        max_length=1,
        choices=GENDER_CHOICES,
        blank=True,
        null=True,
        verbose_name='性别'
    )
    birth_date = models.DateField(
        blank=True,
        null=True,
        verbose_name='出生日期'
    )
    location = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name='所在地区'
    )
    plant_experience = models.CharField(
        max_length=20,
        choices=(
            ('beginner', '新手'),
            ('intermediate', '有一定经验'),
            ('expert', '专家'),
        ),
        default='beginner',
        verbose_name='植物养护经验'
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
        db_table = 'user_profile'
        verbose_name = '用户资料'
        verbose_name_plural = '用户资料'
        ordering = ['-created_at']

    def __str__(self):
        return self.username

    def get_plant_count(self):
        """获取用户拥有的植物数量"""
        return self.plants.count()

    def get_active_alerts(self):
        """获取用户的活跃警报数量"""
        from community.models import Alert
        return Alert.objects.filter(plant__user=self, is_active=True).count()
