from django.urls import path
from . import views

app_name = 'visualization'

urlpatterns = [
    # 仪表盘
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # 植物可视化
    path('plant/<int:plant_pk>/', views.plant_visualization, name='plant_visualization'),
    
    # 实时监控
    path('plant/<int:plant_pk>/realtime/', views.realtime_monitor, name='realtime_monitor'),
    
    # 植物对比
    path('comparison/', views.comparison_view, name='comparison'),
    
    # 数据导出
    path('plant/<int:plant_pk>/export/', views.export_chart_data, name='export_chart_data'),
    
    # API端点
    path('api/plant/<int:plant_pk>/environment/', views.get_environment_chart_data_api, name='get_environment_chart_data'),
    path('api/plant/<int:plant_pk>/health-trend/', views.get_health_trend_chart_data_api, name='get_health_trend_chart_data'),
    path('api/plant/<int:plant_pk>/growth/', views.get_growth_chart_data_api, name='get_growth_chart_data'),
    path('api/plant/<int:plant_pk>/realtime/', views.get_realtime_data_api, name='get_realtime_data'),
    path('api/comparison/', views.get_comparison_chart_data_api, name='get_comparison_chart_data'),
]
