from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages


def home(request):
    return render(request, 'home.html')


@login_required
def dashboard(request):
    from plants.models import Plant
    from sensors.models import SensorAlert, SensorDevice
    from recommendations.models import CareRecommendation
    from community.models import Post
    from django.db.models import Q
    
    user_plants = Plant.objects.filter(user=request.user)
    active_alerts = SensorAlert.objects.filter(
        sensor_device__user=request.user,
        is_active=True
    )[:5]
    active_recommendations = CareRecommendation.objects.filter(
        user=request.user,
        is_active=True
    )[:5]
    recent_posts = Post.objects.filter(
        status='published'
    ).select_related('author')[:3]
    
    plant_count = user_plants.count()
    plant_health_data = []
    for plant in user_plants:
        plant_health_data.append({
            'name': plant.name,
            'health_score': plant.health_score,
            'has_sensor': plant.has_sensor,
            'species_name': plant.species.name if plant.species else '未知品种',
            'pk': plant.pk,
        })
    
    care_logs = []
    for plant in user_plants:
        logs = plant.care_logs.all()[:5]
        for log in logs:
            care_logs.append({
                'plant_name': plant.name,
                'care_type': log.get_care_type_display(),
                'description': log.description,
                'created_at': log.created_at,
            })
    care_logs.sort(key=lambda x: x['created_at'], reverse=True)
    
    context = {
        'user_plants': user_plants[:6],
        'plant_count': plant_count,
        'plant_health_data': plant_health_data,
        'active_alerts': active_alerts,
        'active_recommendations': active_recommendations,
        'recent_posts': recent_posts,
        'care_logs': care_logs[:5],
    }
    
    return render(request, 'dashboard.html', context)
