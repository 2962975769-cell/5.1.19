from django.urls import path
from . import views

app_name = 'plants'

urlpatterns = [
    # 植物品种相关
    path('species/', views.plant_species_list, name='species_list'),
    path('species/<int:pk>/', views.plant_species_detail, name='species_detail'),
    
    # 用户植物相关
    path('', views.plant_list, name='plant_list'),
    path('<int:pk>/', views.plant_detail, name='plant_detail'),
    path('create/', views.plant_create, name='plant_create'),
    path('<int:pk>/edit/', views.plant_edit, name='plant_edit'),
    path('<int:pk>/delete/', views.plant_delete, name='plant_delete'),
    
    # 植物仪表盘
    path('<int:pk>/dashboard/', views.plant_dashboard, name='plant_dashboard'),
    
    # 健康检查
    path('<int:pk>/health-check/', views.plant_health_check, name='plant_health_check'),
    
    # 养护日志
    path('<int:plant_pk>/care-log/create/', views.care_log_create, name='care_log_create'),
    
    # 生长记录
    path('<int:plant_pk>/growth-record/create/', views.growth_record_create, name='growth_record_create'),
]
