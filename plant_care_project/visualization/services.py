"""
数据可视化服务
提供图表数据生成功能
"""
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from django.utils import timezone
from django.db.models import Avg, Max, Min, Count

from sensors.models import SensorData
from plants.models import Plant, GrowthRecord, CareLog
from ai_module.models import HealthPrediction


class VisualizationService:
    """
    可视化服务类
    生成各种图表所需的数据
    """
    
    # 颜色配置
    COLORS = {
        'temperature': '#ff6b6b',
        'humidity': '#4ecdc4',
        'light': '#ffe66d',
        'soil_moisture': '#45b7d1',
        'soil_ph': '#96ceb4',
        'health': '#6c5ce7',
        'growth': '#00b894',
        'warning': '#fdcb6e',
        'danger': '#e17055',
    }
    
    def get_environment_chart_data(
        self, 
        plant: Plant, 
        hours_back: int = 24
    ) -> Dict[str, Any]:
        """
        获取环境参数图表数据
        
        Args:
            plant: 植物对象
            hours_back: 回溯小时数
        
        Returns:
            图表数据字典
        """
        end_time = timezone.now()
        start_time = end_time - timedelta(hours=hours_back)
        
        # 获取传感器数据
        sensor_data = SensorData.objects.filter(
            plant=plant,
            timestamp__gte=start_time,
            timestamp__lte=end_time
        ).order_by('timestamp')
        
        # 准备数据
        labels = []
        temperature_data = []
        humidity_data = []
        light_data = []
        soil_moisture_data = []
        
        # 统计信息
        stats = {
            'temperature': {'min': None, 'max': None, 'avg': None},
            'humidity': {'min': None, 'max': None, 'avg': None},
            'light': {'min': None, 'max': None, 'avg': None},
            'soil_moisture': {'min': None, 'max': None, 'avg': None},
        }
        
        # 理想范围
        ideal_ranges = {}
        if plant.species:
            ideal_ranges = {
                'temperature': {
                    'min': plant.species.ideal_temperature_min,
                    'max': plant.species.ideal_temperature_max,
                },
                'humidity': {
                    'min': plant.species.ideal_humidity_min,
                    'max': plant.species.ideal_humidity_max,
                },
                'light': {
                    'min': plant.species.ideal_light_min,
                    'max': plant.species.ideal_light_max,
                },
                'soil_moisture': {
                    'min': plant.species.ideal_soil_moisture_min,
                    'max': plant.species.ideal_soil_moisture_max,
                },
            }
        
        # 数据点采样（最多显示100个点）
        if sensor_data.count() > 100:
            # 采样数据
            step = sensor_data.count() // 100
            sampled_data = list(sensor_data)[::step]
        else:
            sampled_data = list(sensor_data)
        
        # 提取数据
        temps = []
        hums = []
        lights = []
        sms = []
        
        for data in sampled_data:
            # 根据小时数决定时间格式
            if hours_back <= 24:
                time_label = data.timestamp.strftime('%H:%M')
            else:
                time_label = data.timestamp.strftime('%m-%d %H:%M')
            
            labels.append(time_label)
            
            temp = float(data.temperature) if data.temperature is not None else None
            temp_val = float(data.humidity) if data.humidity is not None else None
            light_val = float(data.light_intensity) if data.light_intensity is not None else None
            sm_val = float(data.soil_moisture) if data.soil_moisture is not None else None
            
            temperature_data.append(temp)
            humidity_data.append(temp_val)
            light_data.append(light_val)
            soil_moisture_data.append(sm_val)
            
            if temp is not None:
                temps.append(temp)
            if temp_val is not None:
                hums.append(temp_val)
            if light_val is not None:
                lights.append(light_val)
            if sm_val is not None:
                sms.append(sm_val)
        
        # 计算统计信息
        if temps:
            stats['temperature'] = {
                'min': min(temps),
                'max': max(temps),
                'avg': sum(temps) / len(temps),
            }
        if hums:
            stats['humidity'] = {
                'min': min(hums),
                'max': max(hums),
                'avg': sum(hums) / len(hums),
            }
        if lights:
            stats['light'] = {
                'min': min(lights),
                'max': max(lights),
                'avg': sum(lights) / len(lights),
            }
        if sms:
            stats['soil_moisture'] = {
                'min': min(sms),
                'max': max(sms),
                'avg': sum(sms) / len(sms),
            }
        
        return {
            'labels': labels,
            'datasets': {
                'temperature': {
                    'label': '温度 (°C)',
                    'data': temperature_data,
                    'borderColor': self.COLORS['temperature'],
                    'backgroundColor': f'{self.COLORS["temperature"]}20',
                    'yAxisID': 'y-temp',
                },
                'humidity': {
                    'label': '湿度 (%)',
                    'data': humidity_data,
                    'borderColor': self.COLORS['humidity'],
                    'backgroundColor': f'{self.COLORS["humidity"]}20',
                    'yAxisID': 'y-hum',
                },
                'light': {
                    'label': '光照 (lux)',
                    'data': light_data,
                    'borderColor': self.COLORS['light'],
                    'backgroundColor': f'{self.COLORS["light"]}20',
                    'yAxisID': 'y-light',
                },
                'soil_moisture': {
                    'label': '土壤湿度 (%)',
                    'data': soil_moisture_data,
                    'borderColor': self.COLORS['soil_moisture'],
                    'backgroundColor': f'{self.COLORS["soil_moisture"]}20',
                    'yAxisID': 'y-sm',
                },
            },
            'stats': stats,
            'ideal_ranges': ideal_ranges,
            'data_count': len(sampled_data),
            'time_range_hours': hours_back,
        }
    
    def get_health_trend_chart_data(
        self, 
        plant: Plant, 
        days_back: int = 30
    ) -> Dict[str, Any]:
        """
        获取健康趋势图表数据
        
        Args:
            plant: 植物对象
            days_back: 回溯天数
        
        Returns:
            图表数据字典
        """
        end_time = timezone.now()
        start_time = end_time - timedelta(days=days_back)
        
        # 获取健康预测记录
        predictions = HealthPrediction.objects.filter(
            plant=plant,
            created_at__gte=start_time,
            created_at__lte=end_time
        ).order_by('created_at')
        
        # 准备数据
        labels = []
        health_scores = []
        temperature_scores = []
        humidity_scores = []
        light_scores = []
        soil_moisture_scores = []
        
        # 采样数据
        if predictions.count() > 60:
            step = predictions.count() // 60
            sampled_data = list(predictions)[::step]
        else:
            sampled_data = list(predictions)
        
        for pred in sampled_data:
            # 根据天数决定时间格式
            if days_back <= 7:
                time_label = pred.created_at.strftime('%m-%d %H:%M')
            else:
                time_label = pred.created_at.strftime('%m-%d')
            
            labels.append(time_label)
            health_scores.append(float(pred.health_score))
            temperature_scores.append(float(pred.temperature_score))
            humidity_scores.append(float(pred.humidity_score))
            light_scores.append(float(pred.light_score))
            soil_moisture_scores.append(float(pred.soil_moisture_score))
        
        # 统计信息
        stats = {}
        if health_scores:
            stats = {
                'current': health_scores[-1] if health_scores else None,
                'min': min(health_scores),
                'max': max(health_scores),
                'avg': sum(health_scores) / len(health_scores),
                'trend': self._calculate_trend(health_scores),
            }
        
        return {
            'labels': labels,
            'datasets': {
                'health_score': {
                    'label': '健康评分',
                    'data': health_scores,
                    'borderColor': self.COLORS['health'],
                    'backgroundColor': f'{self.COLORS["health"]}30',
                    'fill': True,
                },
                'temperature_score': {
                    'label': '温度评分',
                    'data': temperature_scores,
                    'borderColor': self.COLORS['temperature'],
                    'borderDash': [5, 5],
                    'fill': False,
                },
                'humidity_score': {
                    'label': '湿度评分',
                    'data': humidity_scores,
                    'borderColor': self.COLORS['humidity'],
                    'borderDash': [5, 5],
                    'fill': False,
                },
                'light_score': {
                    'label': '光照评分',
                    'data': light_scores,
                    'borderColor': self.COLORS['light'],
                    'borderDash': [5, 5],
                    'fill': False,
                },
                'soil_moisture_score': {
                    'label': '土壤湿度评分',
                    'data': soil_moisture_scores,
                    'borderColor': self.COLORS['soil_moisture'],
                    'borderDash': [5, 5],
                    'fill': False,
                },
            },
            'stats': stats,
            'reference_lines': {
                'excellent': 90,
                'good': 70,
                'fair': 50,
                'poor': 30,
            },
            'data_count': len(sampled_data),
            'time_range_days': days_back,
        }
    
    def get_growth_chart_data(
        self, 
        plant: Plant,
        months_back: int = 12
    ) -> Dict[str, Any]:
        """
        获取生长图表数据
        
        Args:
            plant: 植物对象
            months_back: 回溯月数
        
        Returns:
            图表数据字典
        """
        end_time = timezone.now()
        start_time = end_time - timedelta(days=months_back * 30)
        
        # 获取生长记录
        growth_records = GrowthRecord.objects.filter(
            plant=plant,
            record_date__gte=start_time.date(),
            record_date__lte=end_time.date()
        ).order_by('record_date')
        
        # 获取养护日志统计
        care_logs = CareLog.objects.filter(
            plant=plant,
            created_at__gte=start_time,
            created_at__lte=end_time
        )
        
        # 准备生长数据
        labels = []
        height_data = []
        width_data = []
        leaf_count_data = []
        stem_diameter_data = []
        
        for record in growth_records:
            labels.append(record.record_date.strftime('%Y-%m'))
            height_data.append(float(record.height) if record.height is not None else None)
            width_data.append(float(record.width) if record.width is not None else None)
            leaf_count_data.append(int(record.leaf_count) if record.leaf_count is not None else None)
            stem_diameter_data.append(float(record.stem_diameter) if record.stem_diameter is not None else None)
        
        # 养护统计
        care_stats = {
            'water': care_logs.filter(care_type='water').count(),
            'fertilize': care_logs.filter(care_type='fertilize').count(),
            'prune': care_logs.filter(care_type='prune').count(),
            'repot': care_logs.filter(care_type='repot').count(),
        }
        
        # 生长趋势
        growth_trend = None
        if len(height_data) >= 2 and all(h is not None for h in height_data if h is not None):
            valid_heights = [h for h in height_data if h is not None]
            if len(valid_heights) >= 2:
                growth_rate = (valid_heights[-1] - valid_heights[0]) / len(valid_heights)
                growth_trend = {
                    'rate': growth_rate,
                    'direction': 'increasing' if growth_rate > 0 else 'decreasing' if growth_rate < 0 else 'stable',
                }
        
        return {
            'labels': labels,
            'datasets': {
                'height': {
                    'label': '高度 (cm)',
                    'data': height_data,
                    'borderColor': self.COLORS['growth'],
                    'backgroundColor': f'{self.COLORS["growth"]}20',
                    'fill': True,
                },
                'width': {
                    'label': '宽度 (cm)',
                    'data': width_data,
                    'borderColor': self.COLORS['humidity'],
                    'borderDash': [5, 5],
                    'fill': False,
                },
                'leaf_count': {
                    'label': '叶片数量',
                    'data': leaf_count_data,
                    'borderColor': self.COLORS['light'],
                    'borderDash': [3, 3],
                    'fill': False,
                },
            },
            'care_stats': care_stats,
            'growth_trend': growth_trend,
            'record_count': len(growth_records),
            'time_range_months': months_back,
        }
    
    def get_comparison_chart_data(
        self, 
        user_plants: List[Plant],
        metric: str = 'health_score'
    ) -> Dict[str, Any]:
        """
        获取植物对比图表数据
        
        Args:
            user_plants: 植物列表
            metric: 对比指标
        
        Returns:
            图表数据字典
        """
        labels = []
        data = []
        colors = []
        
        for i, plant in enumerate(user_plants):
            labels.append(plant.name)
            
            # 获取最新的预测或使用当前健康评分
            latest_prediction = HealthPrediction.objects.filter(
                plant=plant
            ).order_by('-created_at').first()
            
            if latest_prediction:
                if metric == 'health_score':
                    value = float(latest_prediction.health_score)
                elif metric == 'temperature_score':
                    value = float(latest_prediction.temperature_score)
                elif metric == 'humidity_score':
                    value = float(latest_prediction.humidity_score)
                elif metric == 'growth_potential':
                    value = float(latest_prediction.growth_potential * 100)
                else:
                    value = float(latest_prediction.health_score)
            else:
                value = float(plant.health_score)
            
            data.append(value)
            
            # 根据评分分配颜色
            if value >= 80:
                colors.append(self.COLORS['growth'])
            elif value >= 60:
                colors.append(self.COLORS['warning'])
            else:
                colors.append(self.COLORS['danger'])
        
        return {
            'labels': labels,
            'datasets': [{
                'label': self._get_metric_label(metric),
                'data': data,
                'backgroundColor': colors,
                'borderColor': colors,
                'borderWidth': 2,
            }],
            'metric': metric,
            'metric_label': self._get_metric_label(metric),
        }
    
    def get_dashboard_summary_data(
        self, 
        user_plants: List[Plant]
    ) -> Dict[str, Any]:
        """
        获取仪表盘汇总数据
        
        Args:
            user_plants: 用户植物列表
        
        Returns:
            汇总数据字典
        """
        # 健康状态分布
        health_distribution = {
            'excellent': 0,
            'good': 0,
            'fair': 0,
            'poor': 0,
            'critical': 0,
        }
        
        # 环境参数汇总
        env_summary = {
            'temperature': {'values': [], 'avg': 0},
            'humidity': {'values': [], 'avg': 0},
            'soil_moisture': {'values': [], 'avg': 0},
        }
        
        for plant in user_plants:
            # 获取最新预测
            latest_pred = HealthPrediction.objects.filter(
                plant=plant
            ).order_by('-created_at').first()
            
            if latest_pred:
                score = latest_pred.health_score
            else:
                score = plant.health_score
            
            # 分类
            if score >= 90:
                health_distribution['excellent'] += 1
            elif score >= 70:
                health_distribution['good'] += 1
            elif score >= 50:
                health_distribution['fair'] += 1
            elif score >= 30:
                health_distribution['poor'] += 1
            else:
                health_distribution['critical'] += 1
            
            # 获取最新传感器数据
            latest_data = SensorData.objects.filter(
                plant=plant
            ).order_by('-timestamp').first()
            
            if latest_data:
                if latest_data.temperature is not None:
                    env_summary['temperature']['values'].append(float(latest_data.temperature))
                if latest_data.humidity is not None:
                    env_summary['humidity']['values'].append(float(latest_data.humidity))
                if latest_data.soil_moisture is not None:
                    env_summary['soil_moisture']['values'].append(float(latest_data.soil_moisture))
        
        # 计算平均值
        for key in env_summary:
            values = env_summary[key]['values']
            if values:
                env_summary[key]['avg'] = sum(values) / len(values)
            else:
                env_summary[key]['avg'] = None
        
        # 准备饼图数据
        pie_labels = []
        pie_data = []
        pie_colors = []
        
        health_configs = [
            ('excellent', '优秀', self.COLORS['growth']),
            ('good', '良好', self.COLORS['light']),
            ('fair', '一般', self.COLORS['warning']),
            ('poor', '较差', self.COLORS['danger']),
            ('critical', '危险', '#d63031'),
        ]
        
        for key, label, color in health_configs:
            if health_distribution[key] > 0:
                pie_labels.append(label)
                pie_data.append(health_distribution[key])
                pie_colors.append(color)
        
        return {
            'health_distribution': health_distribution,
            'pie_chart': {
                'labels': pie_labels,
                'data': pie_data,
                'colors': pie_colors,
            },
            'environment_summary': env_summary,
            'total_plants': len(user_plants),
        }
    
    def _calculate_trend(self, data: List[float]) -> str:
        """
        计算趋势方向
        """
        if len(data) < 3:
            return 'stable'
        
        # 使用最近的10个点计算趋势
        recent_data = data[-10:] if len(data) > 10 else data
        
        # 简单的线性回归斜率
        import numpy as np
        x = np.arange(len(recent_data))
        y = np.array(recent_data)
        
        # 计算斜率
        if len(x) > 1:
            slope, _ = np.polyfit(x, y, 1)
            
            if slope > 0.5:
                return 'improving'
            elif slope < -0.5:
                return 'declining'
        
        return 'stable'
    
    def _get_metric_label(self, metric: str) -> str:
        """获取指标标签"""
        labels = {
            'health_score': '健康评分',
            'temperature_score': '温度评分',
            'humidity_score': '湿度评分',
            'growth_potential': '生长潜力 (%)',
        }
        return labels.get(metric, '健康评分')


# 全局可视化服务实例
visualization_service = VisualizationService()
