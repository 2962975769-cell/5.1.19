"""
健康检查端点
提供系统健康状态监控
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from django.db import connection
from django.db.utils import DatabaseError as DjangoDatabaseError
from django.http import JsonResponse, HttpRequest
from django.views.decorators.http import require_http_methods
from django.core.cache import cache

from .exceptions import DatabaseConnectionError, ServiceUnavailableError

logger = logging.getLogger(__name__)


class HealthCheckStatus:
    """健康状态枚举"""
    HEALTHY = 'healthy'
    DEGRADED = 'degraded'
    UNHEALTHY = 'unhealthy'


class HealthCheckComponent:
    """健康检查组件"""
    
    def __init__(self, name: str, is_critical: bool = True):
        self.name = name
        self.is_critical = is_critical
        self.status = HealthCheckStatus.HEALTHY
        self.error_message: Optional[str] = None
        self.response_time_ms: Optional[float] = None
        self.details: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            'name': self.name,
            'status': self.status,
            'is_critical': self.is_critical,
        }
        
        if self.error_message:
            result['error_message'] = self.error_message
        
        if self.response_time_ms is not None:
            result['response_time_ms'] = self.response_time_ms
        
        if self.details:
            result['details'] = self.details
        
        return result


class DatabaseHealthCheck:
    """数据库健康检查"""
    
    @staticmethod
    def check() -> HealthCheckComponent:
        component = HealthCheckComponent('database', is_critical=True)
        
        start_time = datetime.now()
        try:
            # 执行简单查询测试
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                cursor.fetchone()
            
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            component.status = HealthCheckStatus.HEALTHY
            component.details = {
                'connection': 'active',
                'test_query': 'SELECT 1 passed'
            }
            
        except DjangoDatabaseError as e:
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            component.status = HealthCheckStatus.UNHEALTHY
            component.error_message = f"Database connection error: {str(e)}"
            logger.error(f"Database health check failed: {e}")
        
        except Exception as e:
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            component.status = HealthCheckStatus.DEGRADED
            component.error_message = f"Unknown database error: {str(e)}"
        
        return component


class CacheHealthCheck:
    """缓存健康检查"""
    
    @staticmethod
    def check() -> HealthCheckComponent:
        component = HealthCheckComponent('cache', is_critical=False)
        
        start_time = datetime.now()
        try:
            # 测试缓存读写
            test_key = f'health_check_{datetime.now().timestamp()}'
            test_value = 'ok'
            
            cache.set(test_key, test_value, timeout=10)
            retrieved = cache.get(test_key)
            cache.delete(test_key)
            
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            
            if retrieved == test_value:
                component.status = HealthCheckStatus.HEALTHY
                component.details = {'operation': 'read_write_test_passed'}
            else:
                component.status = HealthCheckStatus.DEGRADED
                component.error_message = "Cache read/write test failed"
                
        except Exception as e:
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            component.status = HealthCheckStatus.DEGRADED
            component.error_message = f"Cache error: {str(e)}"
            logger.warning(f"Cache health check failed: {e}")
        
        return component


class ModelHealthCheck:
    """模型健康检查"""
    
    @staticmethod
    def check() -> HealthCheckComponent:
        component = HealthCheckComponent('ml_model', is_critical=False)
        
        start_time = datetime.now()
        try:
            # 尝试导入相关模块
            from ai_module.model_trainer import default_trainer
            from ai_module.feature_engineering import feature_extractor
            
            # 检查模型是否已加载
            model_loaded = default_trainer.is_trained if hasattr(default_trainer, 'is_trained') else False
            
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            
            if model_loaded:
                component.status = HealthCheckStatus.HEALTHY
                component.details = {
                    'model_loaded': True,
                    'model_type': default_trainer.model_type if hasattr(default_trainer, 'model_type') else 'unknown'
                }
            else:
                component.status = HealthCheckStatus.DEGRADED
                component.error_message = "ML model not trained (using rule-based fallback)"
                component.details = {
                    'fallback_available': True,
                    'fallback_type': 'rule_based'
                }
                
        except ImportError as e:
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            component.status = HealthCheckStatus.DEGRADED
            component.error_message = f"ML module import error: {str(e)}"
            logger.warning(f"Model health check warning: {e}")
            
        except Exception as e:
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            component.status = HealthCheckStatus.DEGRADED
            component.error_message = f"Unknown ML error: {str(e)}"
        
        return component


class DiskHealthCheck:
    """磁盘空间健康检查"""
    
    @staticmethod
    def check() -> HealthCheckComponent:
        component = HealthCheckComponent('disk', is_critical=True)
        
        start_time = datetime.now()
        try:
            import shutil
            import os
            
            # 获取工作目录的磁盘使用情况
            total, used, free = shutil.disk_usage('/')
            
            total_gb = total / (1024**3)
            used_gb = used / (1024**3)
            free_gb = free / (1024**3)
            free_percent = (free / total) * 100
            
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            
            component.details = {
                'total_gb': round(total_gb, 2),
                'used_gb': round(used_gb, 2),
                'free_gb': round(free_gb, 2),
                'free_percent': round(free_percent, 1)
            }
            
            if free_percent < 5:
                component.status = HealthCheckStatus.UNHEALTHY
                component.error_message = f"Critical disk space: only {free_percent:.1f}% free"
            elif free_percent < 10:
                component.status = HealthCheckStatus.DEGRADED
                component.error_message = f"Low disk space: {free_percent:.1f}% free"
            else:
                component.status = HealthCheckStatus.HEALTHY
                
        except Exception as e:
            end_time = datetime.now()
            component.response_time_ms = (end_time - start_time).total_seconds() * 1000
            component.status = HealthCheckStatus.DEGRADED
            component.error_message = f"Disk check error: {str(e)}"
        
        return component


class HealthCheckService:
    """健康检查服务"""
    
    def __init__(self):
        self._checkers: List[Any] = [
            DatabaseHealthCheck,
            CacheHealthCheck,
            ModelHealthCheck,
            DiskHealthCheck,
        ]
    
    def run_checks(self) -> Dict[str, Any]:
        """运行所有健康检查"""
        components: List[HealthCheckComponent] = []
        overall_status = HealthCheckStatus.HEALTHY
        
        for checker in self._checkers:
            try:
                component = checker.check()
                components.append(component)
                
                # 计算整体状态
                if component.status == HealthCheckStatus.UNHEALTHY:
                    if component.is_critical:
                        overall_status = HealthCheckStatus.UNHEALTHY
                    elif overall_status == HealthCheckStatus.HEALTHY:
                        overall_status = HealthCheckStatus.DEGRADED
                elif component.status == HealthCheckStatus.DEGRADED:
                    if overall_status == HealthCheckStatus.HEALTHY:
                        overall_status = HealthCheckStatus.DEGRADED
                        
            except Exception as e:
                logger.error(f"Health check failed for {checker.__name__}: {e}")
                component = HealthCheckComponent(checker.__name__)
                component.status = HealthCheckStatus.DEGRADED
                component.error_message = str(e)
                components.append(component)
                if overall_status == HealthCheckStatus.HEALTHY:
                    overall_status = HealthCheckStatus.DEGRADED
        
        # 准备结果
        result = {
            'status': overall_status,
            'timestamp': datetime.now().isoformat(),
            'uptime_seconds': self._get_uptime(),
            'components': [c.to_dict() for c in components],
        }
        
        # 添加汇总信息
        critical_failures = [c for c in components if c.is_critical and c.status != HealthCheckStatus.HEALTHY]
        non_critical_failures = [c for c in components if not c.is_critical and c.status != HealthCheckStatus.HEALTHY]
        
        result['summary'] = {
            'total_checks': len(components),
            'healthy_count': len([c for c in components if c.status == HealthCheckStatus.HEALTHY]),
            'degraded_count': len([c for c in components if c.status == HealthCheckStatus.DEGRADED]),
            'unhealthy_count': len([c for c in components if c.status == HealthCheckStatus.UNHEALTHY]),
            'critical_failures': len(critical_failures),
            'non_critical_failures': len(non_critical_failures),
        }
        
        return result
    
    def _get_uptime(self) -> float:
        """获取系统运行时间（秒）"""
        try:
            import os
            if hasattr(os, 'getloadavg'):
                # Linux/Unix系统
                uptime_file = '/proc/uptime'
                if os.path.exists(uptime_file):
                    with open(uptime_file, 'r') as f:
                        return float(f.read().split()[0])
            return 0.0
        except Exception:
            return 0.0
    
    def is_ready(self) -> bool:
        """检查系统是否准备好服务请求"""
        try:
            # 只检查关键组件
            db_check = DatabaseHealthCheck.check()
            return db_check.status == HealthCheckStatus.HEALTHY
        except Exception:
            return False


# 健康检查服务单例
health_check_service = HealthCheckService()


@require_http_methods(["GET"])
def health_check(request: HttpRequest) -> JsonResponse:
    """
    健康检查端点
    返回系统整体健康状态和各组件详情
    """
    result = health_check_service.run_checks()
    
    # 根据状态设置HTTP状态码
    if result['status'] == HealthCheckStatus.UNHEALTHY:
        status_code = 503
    elif result['status'] == HealthCheckStatus.DEGRADED:
        status_code = 206  # Partial Content
    else:
        status_code = 200
    
    return JsonResponse(result, status=status_code)


@require_http_methods(["GET"])
def readiness_check(request: HttpRequest) -> JsonResponse:
    """
    就绪检查端点
    用于Kubernetes就绪探针
    """
    is_ready = health_check_service.is_ready()
    
    result = {
        'status': 'ready' if is_ready else 'not_ready',
        'timestamp': datetime.now().isoformat(),
    }
    
    return JsonResponse(result, status=200 if is_ready else 503)


@require_http_methods(["GET"])
def liveness_check(request: HttpRequest) -> JsonResponse:
    """
    存活检查端点
    用于Kubernetes存活探针
    """
    result = {
        'status': 'alive',
        'timestamp': datetime.now().isoformat(),
    }
    
    return JsonResponse(result, status=200)


@require_http_methods(["GET"])
def metrics_check(request: HttpRequest) -> JsonResponse:
    """
    简单的指标端点
    返回关键系统指标
    """
    import sys
    import platform
    
    metrics = {
        'system': {
            'platform': platform.system(),
            'platform_release': platform.release(),
            'python_version': platform.python_version(),
        },
        'timestamp': datetime.now().isoformat(),
    }
    
    try:
        import psutil
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        
        metrics['resources'] = {
            'cpu_percent': cpu_percent,
            'memory_percent': memory.percent,
            'memory_used_mb': memory.used / (1024**2),
            'memory_available_mb': memory.available / (1024**2),
        }
    except ImportError:
        metrics['resources'] = {
            'note': 'psutil not installed for detailed metrics'
        }
    
    return JsonResponse(metrics, status=200)
