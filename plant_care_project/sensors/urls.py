from django.urls import path
from . import views

app_name = 'sensors'

urlpatterns = [
    # 设备管理
    path('devices/', views.device_list, name='device_list'),
    path('devices/create/', views.device_create, name='device_create'),
    path('devices/<int:pk>/', views.device_detail, name='device_detail'),
    path('devices/<int:pk>/edit/', views.device_edit, name='device_edit'),
    path('devices/<int:pk>/delete/', views.device_delete, name='device_delete'),
    path('devices/<int:pk>/bind-plant/', views.device_bind_plant, name='device_bind_plant'),
    
    # 数据生成（模拟）
    path('devices/<int:pk>/generate-data/', views.generate_simulated_data, name='generate_simulated_data'),
    path('devices/<int:pk>/generate-historical/', views.generate_historical_data, name='generate_historical_data'),
    
    # 传感器数据
    path('devices/<int:pk>/data/', views.sensor_data_list, name='sensor_data_list'),
    path('devices/<int:pk>/api/realtime/', views.get_realtime_data_api, name='get_realtime_data_api'),
    
    # 警报管理
    path('alerts/', views.alert_list, name='alert_list'),
    path('alerts/<int:pk>/acknowledge/', views.acknowledge_alert, name='acknowledge_alert'),
]
