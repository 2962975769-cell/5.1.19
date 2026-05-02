from django.urls import path
from . import views

app_name = 'ai'

urlpatterns = [
    # 仪表盘
    path('dashboard/', views.prediction_dashboard, name='dashboard'),
    
    # 植物预测相关
    path('plant/<int:plant_pk>/', views.plant_prediction_detail, name='plant_prediction_detail'),
    path('plant/<int:plant_pk>/history/', views.prediction_history, name='prediction_history'),
    
    # API端点
    path('plant/<int:plant_pk>/predict/', views.run_health_prediction, name='run_health_prediction'),
    path('plant/<int:plant_pk>/detect-anomalies/', views.run_anomaly_detection, name='run_anomaly_detection'),
    path('plant/<int:plant_pk>/forecast/', views.run_growth_forecast, name='run_growth_forecast'),
    path('plant/<int:plant_pk>/chart-data/', views.get_prediction_chart_data, name='get_prediction_chart_data'),
    
    # 异常检测
    path('anomalies/', views.anomaly_list, name='anomaly_list'),
    path('anomalies/<int:anomaly_pk>/resolve/', views.resolve_anomaly, name='resolve_anomaly'),
    
    # 模型训练
    path('training-records/', views.model_training_records, name='training_records'),
    path('train/', views.train_model, name='train_model'),
]
