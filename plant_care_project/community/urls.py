from django.urls import path
from . import views

app_name = 'community'

urlpatterns = [
    # 社区首页
    path('', views.community_home, name='home'),
    
    # 帖子相关
    path('posts/create/', views.post_create, name='post_create'),
    path('posts/<int:post_pk>/', views.post_detail, name='post_detail'),
    path('posts/<int:post_pk>/edit/', views.post_edit, name='post_edit'),
    path('posts/<int:post_pk>/delete/', views.post_delete, name='post_delete'),
    
    # 互动功能
    path('toggle-like/', views.toggle_like, name='toggle_like'),
    path('posts/<int:post_pk>/toggle-bookmark/', views.toggle_bookmark, name='toggle_bookmark'),
    path('posts/<int:post_pk>/comments/', views.comment_create, name='comment_create'),
    
    # 警报相关
    path('alerts/', views.alert_list, name='alert_list'),
    path('alerts/create/', views.alert_create, name='alert_create'),
    path('alerts/<int:alert_pk>/', views.alert_detail, name='alert_detail'),
    path('alerts/<int:alert_pk>/resolve/', views.alert_resolve, name='alert_resolve'),
    
    # 我的内容
    path('my-posts/', views.my_posts, name='my_posts'),
    path('my-alerts/', views.my_alerts, name='my_alerts'),
    path('my-bookmarks/', views.my_bookmarks, name='my_bookmarks'),
    
    # 通知
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/unread-count/', views.get_unread_notifications_count, name='unread_notifications_count'),
    
    # 标签
    path('tags/<str:tag_name>/', views.tag_posts, name='tag_posts'),
    
    # 搜索
    path('search/', views.search, name='search'),
]
