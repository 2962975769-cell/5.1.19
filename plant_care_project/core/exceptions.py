"""
自定义异常类
提供系统的异常层次结构
"""
from typing import Dict, Any, Optional


class PlantCareBaseException(Exception):
    """
    智能植物养护系统基础异常类
    """
    error_code: str = 'BASE_ERROR'
    status_code: int = 500
    message: str = '系统内部错误'
    
    def __init__(
        self,
        message: Optional[str] = None,
        error_code: Optional[str] = None,
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message or self.message
        self.error_code = error_code or self.error_code
        self.status_code = status_code or self.status_code
        self.details = details or {}
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'error_code': self.error_code,
            'message': self.message,
            'status_code': self.status_code,
            'details': self.details,
        }


class ConfigurationError(PlantCareBaseException):
    """
    配置错误异常
    """
    error_code = 'CONFIG_ERROR'
    status_code = 500
    message = '系统配置错误'


class DatabaseError(PlantCareBaseException):
    """
    数据库错误异常
    """
    error_code = 'DATABASE_ERROR'
    status_code = 503
    message = '数据库连接错误'


class DatabaseConnectionError(DatabaseError):
    """
    数据库连接错误
    """
    error_code = 'DB_CONNECTION_ERROR'
    message = '数据库连接失败'


class DatabaseQueryError(DatabaseError):
    """
    数据库查询错误
    """
    error_code = 'DB_QUERY_ERROR'
    message = '数据库查询执行失败'


class DatabaseTimeoutError(DatabaseError):
    """
    数据库超时错误
    """
    error_code = 'DB_TIMEOUT_ERROR'
    message = '数据库操作超时'


class ModelInferenceError(PlantCareBaseException):
    """
    模型推理错误异常
    """
    error_code = 'MODEL_INFERENCE_ERROR'
    status_code = 500
    message = '模型推理失败'


class ModelNotLoadedError(ModelInferenceError):
    """
    模型未加载错误
    """
    error_code = 'MODEL_NOT_LOADED'
    message = '模型未正确加载'


class ModelPredictionError(ModelInferenceError):
    """
    模型预测错误
    """
    error_code = 'MODEL_PREDICTION_ERROR'
    message = '模型预测过程出错'


class FeatureExtractionError(ModelInferenceError):
    """
    特征提取错误
    """
    error_code = 'FEATURE_EXTRACTION_ERROR'
    message = '特征提取失败'


class InsufficientDataError(ModelInferenceError):
    """
    数据不足错误
    """
    error_code = 'INSUFFICIENT_DATA'
    status_code = 400
    message = '数据不足，无法进行预测'


class SensorError(PlantCareBaseException):
    """
    传感器错误异常
    """
    error_code = 'SENSOR_ERROR'
    status_code = 500
    message = '传感器数据错误'


class SensorDataNotFoundError(SensorError):
    """
    传感器数据不存在错误
    """
    error_code = 'SENSOR_DATA_NOT_FOUND'
    status_code = 404
    message = '传感器数据不存在'


class SensorDeviceOfflineError(SensorError):
    """
    传感器设备离线错误
    """
    error_code = 'SENSOR_OFFLINE'
    status_code = 503
    message = '传感器设备离线'


class SensorDataCorruptedError(SensorError):
    """
    传感器数据损坏错误
    """
    error_code = 'SENSOR_DATA_CORRUPTED'
    message = '传感器数据损坏'


class ServiceUnavailableError(PlantCareBaseException):
    """
    服务不可用错误
    用于降级场景
    """
    error_code = 'SERVICE_UNAVAILABLE'
    status_code = 503
    message = '服务暂时不可用'


class ValidationError(PlantCareBaseException):
    """
    验证错误异常
    """
    error_code = 'VALIDATION_ERROR'
    status_code = 400
    message = '参数验证失败'


class AuthenticationError(PlantCareBaseException):
    """
    认证错误异常
    """
    error_code = 'AUTHENTICATION_ERROR'
    status_code = 401
    message = '认证失败'


class AuthorizationError(PlantCareBaseException):
    """
    授权错误异常
    """
    error_code = 'AUTHORIZATION_ERROR'
    status_code = 403
    message = '权限不足'


class ResourceNotFoundError(PlantCareBaseException):
    """
    资源不存在错误
    """
    error_code = 'RESOURCE_NOT_FOUND'
    status_code = 404
    message = '资源不存在'


class RateLimitError(PlantCareBaseException):
    """
    速率限制错误
    """
    error_code = 'RATE_LIMIT_EXCEEDED'
    status_code = 429
    message = '请求过于频繁'


class ExternalServiceError(PlantCareBaseException):
    """
    外部服务错误
    """
    error_code = 'EXTERNAL_SERVICE_ERROR'
    status_code = 502
    message = '外部服务调用失败'


class CacheError(PlantCareBaseException):
    """
    缓存错误
    """
    error_code = 'CACHE_ERROR'
    message = '缓存操作失败'


class FallbackTriggeredError(PlantCareBaseException):
    """
    降级触发错误
    用于标识当前使用的是降级逻辑
    """
    error_code = 'FALLBACK_TRIGGERED'
    message = '触发降级策略'
    
    def __init__(
        self,
        original_error: Optional[Exception] = None,
        fallback_method: str = 'default',
        **kwargs
    ):
        self.original_error = original_error
        self.fallback_method = fallback_method
        super().__init__(**kwargs)


class GracefulDegradation(Exception):
    """
    优雅降级异常
    用于非错误场景的降级，不影响系统运行
    """
    def __init__(
        self,
        message: str,
        fallback_response: Any = None,
    ):
        self.message = message
        self.fallback_response = fallback_response
        super().__init__(message)
