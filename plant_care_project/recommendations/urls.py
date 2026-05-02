from django.urls import path
from . import views

app_name = 'recommendations'

urlpatterns = [
    # 建议首页
    path('', views.recommendations_home, name='home'),
    
    # 建议列表
    path('list/', views.recommendations_list, name='list'),
    path('<int:rec_pk>/', views.recommendation_detail, name='detail'),
    
    # 建议操作
    path('<int:rec_pk>/action/', views.recommendation_action, name='recommendation_action'),
    path('<int:rec_pk>/feedback/', views.submit_feedback, name='submit_feedback'),
    
    # 生成建议
    path('generate/', views.generate_recommendations, name='generate_recommendations'),
    path('generate/<int:plant_pk>/', views.generate_recommendations, name='generate_for_plant'),
    
    # 每日汇总
    path('summaries/', views.daily_summaries, name='summaries'),
    path('summaries/<int:summary_pk>/', views.daily_summary_detail, name='summary_detail'),
    path('summaries/<int:summary_pk>/read/', views.mark_summary_read, name='mark_summary_read'),
    
    # 用户偏好
    path('preferences/', views.preferences, name='preferences'),
    
    # 规则管理
    path('rules/', views.rules_list, name='rules_list'),
    
    # API端点
    path('api/unread-count/', views.get_unread_count_api, name='get_unread_count'),
]
