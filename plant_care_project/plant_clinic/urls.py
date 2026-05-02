from django.urls import path
from . import views

app_name = 'plant_clinic'

urlpatterns = [
    # 诊所首页
    path('', views.clinic_home, name='home'),
    
    # 诊断相关
    path('diagnosis/create/', views.diagnosis_create, name='diagnosis_create'),
    path('diagnosis/<int:diagnosis_pk>/', views.diagnosis_detail, name='diagnosis_detail'),
    path('diagnosis/history/', views.diagnosis_history, name='diagnosis_history'),
    
    # 诊断操作
    path('diagnosis/<int:diagnosis_pk>/confirm/', views.diagnosis_confirm, name='diagnosis_confirm'),
    path('diagnosis/<int:diagnosis_pk>/resolve/', views.diagnosis_resolve, name='diagnosis_resolve'),
    
    # 诊断评论
    path('diagnosis/<int:diagnosis_pk>/comments/', views.comment_create, name='comment_create'),
    
    # 诊断反馈
    path('diagnosis/<int:diagnosis_pk>/feedback/', views.submit_feedback, name='submit_feedback'),
    
    # 治疗方案
    path('diagnosis/<int:diagnosis_pk>/treatment-plan/', views.treatment_plan_create, name='treatment_plan_create'),
    path('treatment-plan/<int:plan_pk>/', views.treatment_plan_detail, name='treatment_plan_detail'),
    path('treatment-plan/<int:plan_pk>/update-status/', views.treatment_plan_update_status, name='treatment_plan_update_status'),
    
    # 病害知识库
    path('diseases/', views.disease_list, name='disease_list'),
    path('diseases/<int:disease_pk>/', views.disease_detail, name='disease_detail'),
    
    # 专家列表
    path('experts/', views.expert_list, name='expert_list'),
    path('experts/<int:expert_pk>/', views.expert_detail, name='expert_detail'),
    
    # API端点
    path('api/quick-diagnosis/', views.quick_diagnosis_api, name='quick_diagnosis_api'),
]
