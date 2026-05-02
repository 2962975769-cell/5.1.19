"""
依赖注入容器
提供服务的注册、解析和生命周期管理
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Type, Optional, Callable, TypeVar, Generic
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T')


class ServiceLifetime(Enum):
    """服务生命周期"""
    TRANSIENT = 'transient'
    SCOPED = 'scoped'
    SINGLETON = 'singleton'


@dataclass
class ServiceDescriptor:
    """服务描述符"""
    service_type: Type
    implementation_type: Optional[Type] = None
    factory: Optional[Callable[..., Any]] = None
    instance: Optional[Any] = None
    lifetime: ServiceLifetime = ServiceLifetime.SINGLETON
    kwargs: Dict[str, Any] = field(default_factory=dict)


class IServiceProvider(ABC):
    """服务提供者接口"""
    
    @abstractmethod
    def get_service(self, service_type: Type[T]) -> Optional[T]:
        """获取服务实例"""
        pass
    
    @abstractmethod
    def get_required_service(self, service_type: Type[T]) -> T:
        """获取必需的服务实例"""
        pass
    
    @abstractmethod
    def create_scope(self) -> 'IServiceScope':
        """创建作用域"""
        pass


class IServiceScope(ABC):
    """服务作用域接口"""
    
    @property
    @abstractmethod
    def service_provider(self) -> IServiceProvider:
        """获取作用域内的服务提供者"""
        pass
    
    @abstractmethod
    def dispose(self):
        """释放作用域资源"""
        pass


class ServiceContainer(IServiceProvider):
    """
    依赖注入容器
    支持单例、作用域和瞬时服务的管理
    """
    
    def __init__(self):
        self._descriptors: Dict[Type, ServiceDescriptor] = {}
        self._singleton_instances: Dict[Type, Any] = {}
        self._scoped_services: Dict[int, Dict[Type, Any]] = {}
        self._scope_counter: int = 0
        self._built: bool = False
    
    def register(
        self,
        service_type: Type[T],
        implementation_type: Optional[Type] = None,
        factory: Optional[Callable[..., T]] = None,
        instance: Optional[T] = None,
        lifetime: ServiceLifetime = ServiceLifetime.SINGLETON,
        **kwargs
    ) -> 'ServiceContainer':
        """
        注册服务
        
        Args:
            service_type: 服务类型（接口或基类）
            implementation_type: 实现类型
            factory: 工厂函数
            instance: 已创建的实例
            lifetime: 生命周期
            **kwargs: 构造函数参数
        """
        if self._built:
            raise RuntimeError("Container is already built and cannot be modified")
        
        descriptor = ServiceDescriptor(
            service_type=service_type,
            implementation_type=implementation_type or service_type,
            factory=factory,
            instance=instance,
            lifetime=lifetime,
            kwargs=kwargs
        )
        
        self._descriptors[service_type] = descriptor
        return self
    
    def register_singleton(
        self,
        service_type: Type[T],
        implementation: Optional[Type[T]] = None,
        **kwargs
    ) -> 'ServiceContainer':
        """注册单例服务"""
        return self.register(
            service_type,
            implementation_type=implementation,
            lifetime=ServiceLifetime.SINGLETON,
            **kwargs
        )
    
    def register_scoped(
        self,
        service_type: Type[T],
        implementation: Optional[Type[T]] = None,
        **kwargs
    ) -> 'ServiceContainer':
        """注册作用域服务"""
        return self.register(
            service_type,
            implementation_type=implementation,
            lifetime=ServiceLifetime.SCOPED,
            **kwargs
        )
    
    def register_transient(
        self,
        service_type: Type[T],
        implementation: Optional[Type[T]] = None,
        **kwargs
    ) -> 'ServiceContainer':
        """注册瞬时服务"""
        return self.register(
            service_type,
            implementation_type=implementation,
            lifetime=ServiceLifetime.TRANSIENT,
            **kwargs
        )
    
    def register_instance(
        self,
        service_type: Type[T],
        instance: T
    ) -> 'ServiceContainer':
        """注册现有实例作为单例"""
        return self.register(
            service_type,
            instance=instance,
            lifetime=ServiceLifetime.SINGLETON
        )
    
    def register_factory(
        self,
        service_type: Type[T],
        factory: Callable[['IServiceProvider'], T],
        lifetime: ServiceLifetime = ServiceLifetime.SINGLETON
    ) -> 'ServiceContainer':
        """使用工厂函数注册服务"""
        return self.register(
            service_type,
            factory=factory,
            lifetime=lifetime
        )
    
    def build(self) -> 'ServiceContainer':
        """构建容器"""
        self._built = True
        return self
    
    def _create_instance(
        self,
        descriptor: ServiceDescriptor,
        scope_id: Optional[int] = None
    ) -> Any:
        """创建服务实例"""
        # 如果有工厂函数，使用工厂函数
        if descriptor.factory:
            return descriptor.factory(self)
        
        # 如果有现成实例，返回实例
        if descriptor.instance is not None:
            return descriptor.instance
        
        # 否则使用构造函数创建
        implementation_type = descriptor.implementation_type or descriptor.service_type
        
        # 解析构造函数依赖
        try:
            import inspect
            sig = inspect.signature(implementation_type.__init__)
            
            # 排除self参数
            params = {k: v for k, v in sig.parameters.items() if k != 'self'}
            
            # 尝试解析依赖
            constructor_kwargs = {}
            for param_name, param in params.items():
                # 先检查显式传入的参数
                if param_name in descriptor.kwargs:
                    constructor_kwargs[param_name] = descriptor.kwargs[param_name]
                # 再尝试从容器解析
                elif param.annotation != inspect.Parameter.empty:
                    try:
                        dependency = self.get_service(param.annotation, scope_id)
                        if dependency is not None:
                            constructor_kwargs[param_name] = dependency
                    except Exception:
                        # 如果依赖解析失败，跳过
                        pass
            
            return implementation_type(**constructor_kwargs)
            
        except Exception as e:
            logger.error(f"Failed to create instance of {implementation_type}: {e}")
            raise
    
    def get_service(self, service_type: Type[T], scope_id: Optional[int] = None) -> Optional[T]:
        """获取服务实例"""
        if service_type not in self._descriptors:
            return None
        
        descriptor = self._descriptors[service_type]
        
        if descriptor.lifetime == ServiceLifetime.SINGLETON:
            # 单例：检查是否已创建
            if service_type in self._singleton_instances:
                return self._singleton_instances[service_type]
            
            instance = self._create_instance(descriptor)
            self._singleton_instances[service_type] = instance
            return instance
        
        elif descriptor.lifetime == ServiceLifetime.SCOPED:
            # 作用域：检查当前作用域
            if scope_id is None:
                # 如果没有作用域，创建临时单例
                return self._create_instance(descriptor)
            
            if scope_id not in self._scoped_services:
                self._scoped_services[scope_id] = {}
            
            scoped_services = self._scoped_services[scope_id]
            if service_type in scoped_services:
                return scoped_services[service_type]
            
            instance = self._create_instance(descriptor, scope_id)
            scoped_services[service_type] = instance
            return instance
        
        else:
            # 瞬时：每次都创建新实例
            return self._create_instance(descriptor, scope_id)
    
    def get_required_service(self, service_type: Type[T], scope_id: Optional[int] = None) -> T:
        """获取必需的服务实例"""
        instance = self.get_service(service_type, scope_id)
        if instance is None:
            raise ValueError(f"Service {service_type} is not registered")
        return instance
    
    def create_scope(self) -> 'ServiceScope':
        """创建作用域"""
        self._scope_counter += 1
        return ServiceScope(self._scope_counter, self)
    
    def dispose_scope(self, scope_id: int):
        """释放作用域"""
        if scope_id in self._scoped_services:
            # 释放作用域内的所有服务
            scoped_services = self._scoped_services[scope_id]
            for instance in scoped_services.values():
                if hasattr(instance, 'dispose'):
                    try:
                        instance.dispose()
                    except Exception as e:
                        logger.warning(f"Error disposing service: {e}")
            del self._scoped_services[scope_id]
    
    def dispose(self):
        """释放所有资源"""
        # 释放单例服务
        for instance in self._singleton_instances.values():
            if hasattr(instance, 'dispose'):
                try:
                    instance.dispose()
                except Exception as e:
                    logger.warning(f"Error disposing singleton service: {e}")
        
        # 释放所有作用域
        for scope_id in list(self._scoped_services.keys()):
            self.dispose_scope(scope_id)
        
        self._singleton_instances.clear()
        self._descriptors.clear()


class ServiceScope(IServiceScope):
    """服务作用域"""
    
    def __init__(self, scope_id: int, container: ServiceContainer):
        self._scope_id = scope_id
        self._container = container
        self._service_provider = ScopedServiceProvider(scope_id, container)
    
    @property
    def service_provider(self) -> IServiceProvider:
        return self._service_provider
    
    def dispose(self):
        self._container.dispose_scope(self._scope_id)
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.dispose()


class ScopedServiceProvider(IServiceProvider):
    """作用域服务提供者"""
    
    def __init__(self, scope_id: int, container: ServiceContainer):
        self._scope_id = scope_id
        self._container = container
    
    def get_service(self, service_type: Type[T]) -> Optional[T]:
        return self._container.get_service(service_type, self._scope_id)
    
    def get_required_service(self, service_type: Type[T]) -> T:
        return self._container.get_required_service(service_type, self._scope_id)
    
    def create_scope(self) -> IServiceScope:
        return self._container.create_scope()


class ServiceLocator:
    """
    服务定位器（全局访问点）
    提供静态方法访问容器
    """
    
    _container: Optional[ServiceContainer] = None
    
    @classmethod
    def set_container(cls, container: ServiceContainer):
        """设置全局容器"""
        cls._container = container
    
    @classmethod
    def get_container(cls) -> ServiceContainer:
        """获取全局容器"""
        if cls._container is None:
            cls._container = ServiceContainer()
        return cls._container
    
    @classmethod
    def get(cls, service_type: Type[T]) -> Optional[T]:
        """获取服务"""
        return cls.get_container().get_service(service_type)
    
    @classmethod
    def get_required(cls, service_type: Type[T]) -> T:
        """获取必需的服务"""
        return cls.get_container().get_required_service(service_type)
    
    @classmethod
    def create_scope(cls) -> ServiceScope:
        """创建作用域"""
        return cls.get_container().create_scope()


def inject(*dependency_types):
    """
    依赖注入装饰器
    用于注入依赖到函数或方法
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # 解析依赖
            container = ServiceLocator.get_container()
            resolved_deps = []
            for dep_type in dependency_types:
                dep = container.get_service(dep_type)
                resolved_deps.append(dep)
            
            # 调用原函数，将依赖作为参数传入
            return func(*args, *resolved_deps, **kwargs)
        return wrapper
    return decorator
