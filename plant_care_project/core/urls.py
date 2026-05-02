"""
Core应用URL配置
健康检查端点
"""
from django.urls import path
from .health_check import (
    health_check,
    readiness_check,
    liveness_check,
    metrics_check,
)

app_name = 'core'

urlpatterns = [
    path('health/', health_check, name='health_check'),
    path('health/ready/', readiness_check, name='readiness_check'),
    path('health/alive/', liveness_check, name='liveness_check'),
    path('health/metrics/', metrics_check, name='metrics_check'),
]
