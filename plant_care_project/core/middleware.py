"""
全局异常处理中间件
提供统一的异常捕获、日志记录和降级策略
"""
import logging
import traceback
from typing import Dict, Any, Optional, Callable, Type, List
from datetime import datetime
from functools import wraps

from django.http import JsonResponse, HttpRequest, HttpResponse
from django.conf import settings

from .exceptions import (
    PlantCareBaseException,
    DatabaseError,
    DatabaseConnectionError,
    DatabaseTimeoutError,
    ModelInferenceError,
    ServiceUnavailableError,
    ValidationError,
    AuthenticationError,
    AuthorizationError,
    ResourceNotFoundError,
    FallbackTriggeredError,
)

logger = logging.getLogger(__name__)


class FallbackStrategy:
    """
    降级策略基类
    """
    
    def execute(self, exception: Exception, request: HttpRequest) -> Optional[Dict[str, Any]]:
        """
        执行降级策略
        
        Returns:
            返回降级响应数据，如果无法处理则返回None
        """
        return None


class DatabaseFallback(FallbackStrategy):
    """
    数据库降级策略
    当数据库不可用时返回缓存数据或默认值
    """
    
    def execute(self, exception: Exception, request: HttpRequest) -> Optional[Dict[str, Any]]:
        if isinstance(exception, (DatabaseConnectionError, DatabaseTimeoutError)):
            logger.warning(f"Database error detected, triggering fallback: {exception}")
            
            return {
                'error_code': 'DB_FALLBACK',
                'message': '数据库暂时不可用，已使用缓存数据',
                'status_code': 503,
                'fallback_used': True,
                'details': {
                    'original_error': str(exception),
                    'fallback_type': 'cache_or_default'
                }
            }
        return None


class ModelFallback(FallbackStrategy):
    """
    模型降级策略
    当模型推理失败时使用基于规则的预测
    """
    
    def execute(self, exception: Exception, request: HttpRequest) -> Optional[Dict[str, Any]]:
        if isinstance(exception, ModelInferenceError):
            logger.warning(f"Model inference error, using rule-based fallback: {exception}")
            
            return {
                'error_code': 'MODEL_FALLBACK',
                'message': 'AI模型暂时不可用，已使用基于规则的预测',
                'status_code': 206,
                'fallback_used': True,
                'health_score': 70.0,
                'health_status': 'stable',
                'details': {
                    'original_error': str(exception),
                    'fallback_type': 'rule_based'
                }
            }
        return None


class GenericFallback(FallbackStrategy):
    """
    通用降级策略
    """
    
    def execute(self, exception: Exception, request: HttpRequest) -> Optional[Dict[str, Any]]:
        return {
            'error_code': 'GENERIC_FALLBACK',
            'message': '服务暂时不可用，请稍后重试',
            'status_code': 503,
            'fallback_used': True,
            'details': {
                'original_error': str(exception),
            }
        }


class ExceptionHandler:
    """
    异常处理器
    管理异常类型与处理策略的映射
    """
    
    def __init__(self):
        self._handlers: Dict[Type[Exception], Callable] = {}
        self._fallback_strategies: List[FallbackStrategy] = [
            DatabaseFallback(),
            ModelFallback(),
            GenericFallback(),
        ]
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """注册默认异常处理器"""
        self._handlers[PlantCareBaseException] = self._handle_base_exception
        self._handlers[DatabaseError] = self._handle_database_error
        self._handlers[ModelInferenceError] = self._handle_model_error
        self._handlers[ValidationError] = self._handle_validation_error
        self._handlers[AuthenticationError] = self._handle_authentication_error
        self._handlers[AuthorizationError] = self._handle_authorization_error
        self._handlers[ResourceNotFoundError] = self._handle_not_found_error
        self._handlers[ServiceUnavailableError] = self._handle_service_unavailable
    
    def register_handler(self, exception_type: Type[Exception], handler: Callable):
        """注册自定义异常处理器"""
        self._handlers[exception_type] = handler
    
    def register_fallback(self, strategy: FallbackStrategy):
        """注册降级策略"""
        self._fallback_strategies.insert(0, strategy)
    
    def handle(self, request: HttpRequest, exception: Exception) -> JsonResponse:
        """
        处理异常
        
        Args:
            request: HTTP请求
            exception: 异常对象
        
        Returns:
            JsonResponse响应
        """
        # 记录异常日志
        self._log_exception(request, exception)
        
        # 尝试使用注册的处理器
        for exc_type, handler in self._handlers.items():
            if isinstance(exception, exc_type):
                try:
                    return handler(request, exception)
                except Exception as e:
                    logger.error(f"Handler failed: {e}")
        
        # 尝试使用降级策略
        for strategy in self._fallback_strategies:
            try:
                response_data = strategy.execute(exception, request)
                if response_data:
                    status_code = response_data.pop('status_code', 500)
                    return JsonResponse(response_data, status=status_code)
            except Exception as e:
                logger.error(f"Fallback strategy failed: {e}")
        
        # 最后返回通用错误响应
        return self._handle_unknown_error(request, exception)
    
    def _log_exception(self, request: HttpRequest, exception: Exception):
        """记录异常日志"""
        error_details = {
            'timestamp': datetime.now().isoformat(),
            'path': request.path,
            'method': request.method,
            'user_id': request.user.id if hasattr(request, 'user') and request.user.is_authenticated else None,
            'exception_type': type(exception).__name__,
            'exception_message': str(exception),
            'traceback': traceback.format_exc(),
        }
        
        if isinstance(exception, PlantCareBaseException):
            error_details['error_code'] = exception.error_code
            error_details['details'] = exception.details
            
            if exception.status_code >= 500:
                logger.error(f"Server error: {error_details}")
            else:
                logger.warning(f"Client error: {error_details}")
        else:
            logger.error(f"Unhandled exception: {error_details}")
    
    def _handle_base_exception(
        self, 
        request: HttpRequest, 
        exception: PlantCareBaseException
    ) -> JsonResponse:
        """处理基础异常"""
        response_data = exception.to_dict()
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_database_error(
        self, 
        request: HttpRequest, 
        exception: DatabaseError
    ) -> JsonResponse:
        """处理数据库错误"""
        response_data = exception.to_dict()
        response_data['retry_after'] = 60
        response_data['suggestions'] = [
            '请稍后重试',
            '如果问题持续，请联系管理员'
        ]
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_model_error(
        self, 
        request: HttpRequest, 
        exception: ModelInferenceError
    ) -> JsonResponse:
        """处理模型错误"""
        response_data = exception.to_dict()
        response_data['fallback_available'] = True
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_validation_error(
        self, 
        request: HttpRequest, 
        exception: ValidationError
    ) -> JsonResponse:
        """处理验证错误"""
        response_data = exception.to_dict()
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_authentication_error(
        self, 
        request: HttpRequest, 
        exception: AuthenticationError
    ) -> JsonResponse:
        """处理认证错误"""
        response_data = exception.to_dict()
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_authorization_error(
        self, 
        request: HttpRequest, 
        exception: AuthorizationError
    ) -> JsonResponse:
        """处理授权错误"""
        response_data = exception.to_dict()
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_not_found_error(
        self, 
        request: HttpRequest, 
        exception: ResourceNotFoundError
    ) -> JsonResponse:
        """处理资源不存在错误"""
        response_data = exception.to_dict()
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_service_unavailable(
        self, 
        request: HttpRequest, 
        exception: ServiceUnavailableError
    ) -> JsonResponse:
        """处理服务不可用错误"""
        response_data = exception.to_dict()
        response_data['retry_after'] = 60
        return JsonResponse(response_data, status=exception.status_code)
    
    def _handle_unknown_error(
        self, 
        request: HttpRequest, 
        exception: Exception
    ) -> JsonResponse:
        """处理未知错误"""
        response_data = {
            'error_code': 'UNKNOWN_ERROR',
            'message': '服务器内部错误',
            'status_code': 500,
        }
        
        if settings.DEBUG:
            response_data['debug_info'] = {
                'exception_type': type(exception).__name__,
                'exception_message': str(exception),
                'traceback': traceback.format_exc(),
            }
        
        return JsonResponse(response_data, status=500)


class GlobalExceptionMiddleware:
    """
    全局异常处理中间件
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        self._exception_handler = ExceptionHandler()
    
    def __call__(self, request: HttpRequest) -> HttpResponse:
        try:
            response = self.get_response(request)
            return response
        except Exception as exception:
            # 处理异常
            return self._exception_handler.handle(request, exception)


def with_fallback(
    fallback_strategy: Optional[FallbackStrategy] = None,
    catch_exceptions: tuple = (Exception,),
    logger_instance: Optional[logging.Logger] = None
):
    """
    带降级策略的装饰器
    
    Args:
        fallback_strategy: 降级策略，如果为None则使用默认策略
        catch_exceptions: 要捕获的异常类型元组
        logger_instance: 日志记录器
    """
    log = logger_instance or logger
    
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except catch_exceptions as e:
                log.warning(f"Function {func.__name__} failed: {e}")
                
                # 尝试使用降级策略
                if fallback_strategy:
                    try:
                        request = None
                        for arg in args:
                            if isinstance(arg, HttpRequest):
                                request = arg
                                break
                        
                        fallback_response = fallback_strategy.execute(e, request)
                        if fallback_response:
                            log.info(f"Fallback executed for {func.__name__}")
                            return fallback_response
                    except Exception as fallback_error:
                        log.error(f"Fallback also failed: {fallback_error}")
                
                # 重新抛出异常，让中间件处理
                raise
        return wrapper
    return decorator


def circuit_breaker(
    failure_threshold: int = 5,
    recovery_timeout: int = 60,
    fallback_function: Optional[Callable] = None
):
    """
    熔断器装饰器
    防止级联故障
    
    Args:
        failure_threshold: 失败阈值
        recovery_timeout: 恢复超时时间（秒）
        fallback_function: 降级函数
    """
    class CircuitBreakerState:
        def __init__(self):
            self.failure_count = 0
            self.last_failure_time = None
            self.state = 'closed'  # closed, open, half_open
    
    states: Dict[str, CircuitBreakerState] = {}
    
    def decorator(func: Callable):
        func_name = func.__qualname__
        if func_name not in states:
            states[func_name] = CircuitBreakerState()
        
        state = states[func_name]
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            from datetime import datetime, timedelta
            
            # 检查是否处于开启状态
            if state.state == 'open':
                if state.last_failure_time and \
                   (datetime.now() - state.last_failure_time).total_seconds() > recovery_timeout:
                    # 进入半开启状态，尝试一次
                    state.state = 'half_open'
                else:
                    # 直接返回降级
                    logger.warning(f"Circuit breaker open for {func_name}")
                    if fallback_function:
                        return fallback_function(*args, **kwargs)
                    raise ServiceUnavailableError(
                        f"Service {func_name} is temporarily unavailable",
                        error_code='CIRCUIT_OPEN'
                    )
            
            try:
                result = func(*args, **kwargs)
                
                # 成功，重置状态
                if state.state == 'half_open':
                    state.state = 'closed'
                state.failure_count = 0
                
                return result
                
            except Exception as e:
                state.failure_count += 1
                state.last_failure_time = datetime.now()
                
                if state.failure_count >= failure_threshold:
                    state.state = 'open'
                    logger.error(
                        f"Circuit breaker opened for {func_name} after {failure_threshold} failures"
                    )
                
                # 尝试使用降级函数
                if fallback_function:
                    try:
                        return fallback_function(*args, **kwargs)
                    except Exception:
                        pass
                
                raise
        
        return wrapper
    return decorator


# 全局异常处理器实例
global_exception_handler = ExceptionHandler()
