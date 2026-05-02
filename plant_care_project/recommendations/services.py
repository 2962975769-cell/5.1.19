"""
养护建议生成服务
根据传感器数据和AI预测生成个性化养护建议
"""
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from django.utils import timezone
from django.db.models import Q, Avg, Max, Min

from .models import (
    CareRecommendation, RecommendationRule, UserPreference,
    RecommendationFeedback, DailySummary
)
from plants.models import Plant
from sensors.models import SensorData, SensorAlert
from ai_module.models import HealthPrediction, AnomalyDetection
from ai_module.services import health_prediction_service


class RecommendationGenerator:
    """
    养护建议生成器
    """
    
    # 默认规则配置
    DEFAULT_RULES = [
        # 温度相关
        {
            'name': '高温警告',
            'rule_type': 'threshold',
            'target_parameter': 'temperature',
            'conditions': {'operator': '>', 'value': 32, 'duration_minutes': 60},
            'recommendation_template': {
                'title': '温度过高警告',
                'description': '当前环境温度过高，可能对植物造成热胁迫。',
                'action_items': [
                    '移至阴凉处或使用遮阳网',
                    '增加通风',
                    '避免阳光直射',
                    '地面喷水降温',
                ],
                'recommendation_type': 'temperature',
                'priority': 'high',
            },
        },
        {
            'name': '低温警告',
            'rule_type': 'threshold',
            'target_parameter': 'temperature',
            'conditions': {'operator': '<', 'value': 10, 'duration_minutes': 60},
            'recommendation_template': {
                'title': '温度过低警告',
                'description': '当前环境温度过低，可能对植物造成冷害。',
                'action_items': [
                    '移至温暖室内',
                    '使用加热设备（注意安全）',
                    '避免冷风直吹',
                    '减少浇水量',
                ],
                'recommendation_type': 'temperature',
                'priority': 'high',
            },
        },
        
        # 湿度相关
        {
            'name': '高湿警告',
            'rule_type': 'threshold',
            'target_parameter': 'humidity',
            'conditions': {'operator': '>', 'value': 85, 'duration_minutes': 120},
            'recommendation_template': {
                'title': '湿度过高警告',
                'description': '当前环境湿度过高，易诱发病害。',
                'action_items': [
                    '加强通风',
                    '减少浇水频率',
                    '避免叶面喷水',
                    '使用除湿设备',
                ],
                'recommendation_type': 'humidity',
                'priority': 'medium',
            },
        },
        {
            'name': '低湿警告',
            'rule_type': 'threshold',
            'target_parameter': 'humidity',
            'conditions': {'operator': '<', 'value': 30, 'duration_minutes': 120},
            'recommendation_template': {
                'title': '湿度过低警告',
                'description': '当前环境湿度过低，可能导致植物脱水。',
                'action_items': [
                    '使用加湿器',
                    '将植物放置在湿度较高的位置',
                    '定期喷水',
                    '使用托盘增湿法',
                ],
                'recommendation_type': 'humidity',
                'priority': 'medium',
            },
        },
        
        # 土壤湿度相关
        {
            'name': '土壤过湿警告',
            'rule_type': 'threshold',
            'target_parameter': 'soil_moisture',
            'conditions': {'operator': '>', 'value': 80, 'duration_minutes': 180},
            'recommendation_template': {
                'title': '土壤过湿警告',
                'description': '土壤湿度过高，可能导致根系腐烂。',
                'action_items': [
                    '立即停止浇水',
                    '检查排水孔是否堵塞',
                    '松土增加透气性',
                    '移至通风处加速干燥',
                ],
                'recommendation_type': 'watering',
                'priority': 'high',
            },
        },
        {
            'name': '土壤干燥警告',
            'rule_type': 'threshold',
            'target_parameter': 'soil_moisture',
            'conditions': {'operator': '<', 'value': 20, 'duration_minutes': 60},
            'recommendation_template': {
                'title': '土壤干燥警告',
                'description': '土壤过于干燥，植物可能缺水。',
                'action_items': [
                    '立即浇透水',
                    '检查盆土保水性',
                    '增加覆盖物减少蒸发',
                    '调整浇水频率',
                ],
                'recommendation_type': 'watering',
                'priority': 'high',
            },
        },
        
        # 光照相关
        {
            'name': '光照不足警告',
            'rule_type': 'threshold',
            'target_parameter': 'light_intensity',
            'conditions': {'operator': '<', 'value': 500, 'duration_hours': 8},
            'recommendation_template': {
                'title': '光照不足警告',
                'description': '当前光照不足，可能影响植物生长。',
                'action_items': [
                    '将植物移动到光照更好的位置',
                    '考虑使用补光灯',
                    '清理窗户或遮挡物',
                ],
                'recommendation_type': 'lighting',
                'priority': 'medium',
            },
        },
        {
            'name': '光照过强警告',
            'rule_type': 'threshold',
            'target_parameter': 'light_intensity',
            'conditions': {'operator': '>', 'value': 15000, 'duration_minutes': 120},
            'recommendation_template': {
                'title': '光照过强警告',
                'description': '当前光照过强，可能灼伤叶片。',
                'action_items': [
                    '移至阴凉处或使用遮阳网',
                    '避免中午强光直射',
                    '定期喷水降温增湿',
                ],
                'recommendation_type': 'lighting',
                'priority': 'medium',
            },
        },
    ]
    
    def __init__(self):
        # 加载规则
        self.rules = self._load_rules()
    
    def _load_rules(self) -> List[Dict]:
        """
        加载规则（从数据库或默认配置）
        """
        # 首先尝试从数据库加载
        db_rules = RecommendationRule.objects.filter(is_active=True)
        
        if db_rules.exists():
            rules = []
            for rule in db_rules:
                rules.append({
                    'id': rule.id,
                    'name': rule.name,
                    'rule_type': rule.rule_type,
                    'target_parameter': rule.target_parameter,
                    'conditions': rule.conditions,
                    'recommendation_template': rule.recommendation_template,
                    'priority': rule.priority,
                    'recommendation_type': rule.recommendation_type,
                })
            return rules
        
        # 如果数据库没有规则，使用默认规则
        return self.DEFAULT_RULES
    
    def generate_recommendations_for_plant(
        self,
        plant: Plant,
        hours_back: int = 24
    ) -> List[CareRecommendation]:
        """
        为植物生成养护建议
        
        Args:
            plant: 植物对象
            hours_back: 回溯小时数
        
        Returns:
            建议列表
        """
        recommendations = []
        
        # 1. 基于传感器数据生成建议
        sensor_recommendations = self._generate_from_sensor_data(plant, hours_back)
        recommendations.extend(sensor_recommendations)
        
        # 2. 基于健康预测生成建议
        health_recommendations = self._generate_from_health_prediction(plant)
        recommendations.extend(health_recommendations)
        
        # 3. 基于异常检测生成建议
        anomaly_recommendations = self._generate_from_anomalies(plant)
        recommendations.extend(anomaly_recommendations)
        
        # 4. 基于传感器警报生成建议
        alert_recommendations = self._generate_from_alerts(plant)
        recommendations.extend(alert_recommendations)
        
        # 5. 基于养护历史生成建议
        history_recommendations = self._generate_from_care_history(plant)
        recommendations.extend(history_recommendations)
        
        # 保存建议
        saved_recommendations = []
        for rec in recommendations:
            # 检查是否已存在相同的活跃建议
            existing = CareRecommendation.objects.filter(
                plant=plant,
                user=plant.user,
                title=rec['title'],
                is_active=True
            ).first()
            
            if not existing:
                # 创建新建议
                new_rec = CareRecommendation.objects.create(
                    plant=plant,
                    user=plant.user,
                    recommendation_type=rec.get('type', 'general'),
                    priority=rec.get('priority', 'medium'),
                    title=rec['title'],
                    description=rec['description'],
                    action_items=rec.get('action_items', []),
                    trigger_reason=rec.get('trigger_reason', ''),
                    trigger_data=rec.get('trigger_data', {}),
                )
                saved_recommendations.append(new_rec)
        
        return saved_recommendations
    
    def _generate_from_sensor_data(
        self,
        plant: Plant,
        hours_back: int
    ) -> List[Dict]:
        """
        基于传感器数据生成建议
        """
        recommendations = []
        
        # 获取传感器数据
        end_time = timezone.now()
        start_time = end_time - timedelta(hours=hours_back)
        
        sensor_data = SensorData.objects.filter(
            plant=plant,
            timestamp__gte=start_time,
            timestamp__lte=end_time
        ).order_by('timestamp')
        
        if not sensor_data.exists():
            return recommendations
        
        # 分析各参数
        data_analysis = self._analyze_sensor_data(sensor_data, plant)
        
        # 应用规则
        for rule in self.rules:
            if self._check_rule_match(rule, data_analysis, plant):
                rec = self._create_recommendation_from_rule(rule, data_analysis, plant)
                recommendations.append(rec)
        
        return recommendations
    
    def _analyze_sensor_data(
        self,
        sensor_data,
        plant: Plant
    ) -> Dict:
        """
        分析传感器数据
        """
        analysis = {
            'parameters': {},
            'trends': {},
            'statuses': {},
            'species_ideal': {},
        }
        
        # 获取植物理想参数
        if plant.species:
            analysis['species_ideal'] = {
                'temperature': {
                    'min': plant.species.ideal_temperature_min,
                    'max': plant.species.ideal_temperature_max,
                    'ideal': (plant.species.ideal_temperature_min + plant.species.ideal_temperature_max) / 2,
                },
                'humidity': {
                    'min': plant.species.ideal_humidity_min,
                    'max': plant.species.ideal_humidity_max,
                    'ideal': (plant.species.ideal_humidity_min + plant.species.ideal_humidity_max) / 2,
                },
                'light_intensity': {
                    'min': plant.species.ideal_light_min,
                    'max': plant.species.ideal_light_max,
                    'ideal': (plant.species.ideal_light_min + plant.species.ideal_light_max) / 2,
                },
                'soil_moisture': {
                    'min': plant.species.ideal_soil_moisture_min,
                    'max': plant.species.ideal_soil_moisture_max,
                    'ideal': (plant.species.ideal_soil_moisture_min + plant.species.ideal_soil_moisture_max) / 2,
                },
            }
        
        # 分析各参数
        params = ['temperature', 'humidity', 'light_intensity', 'soil_moisture', 'soil_ph']
        
        for param in params:
            values = []
            for data in sensor_data:
                value = getattr(data, param, None)
                if value is not None:
                    values.append(value)
            
            if values:
                analysis['parameters'][param] = {
                    'mean': sum(values) / len(values),
                    'min': min(values),
                    'max': max(values),
                    'latest': values[-1],
                    'count': len(values),
                }
                
                # 计算趋势
                if len(values) >= 10:
                    # 简单趋势计算
                    recent = values[-10:]
                    older = values[:10] if len(values) >= 20 else values[:len(values)//2]
                    
                    if recent and older:
                        recent_mean = sum(recent) / len(recent)
                        older_mean = sum(older) / len(older)
                        analysis['trends'][param] = {
                            'direction': 'increasing' if recent_mean > older_mean else 'decreasing' if recent_mean < older_mean else 'stable',
                            'change': recent_mean - older_mean,
                        }
        
        # 获取最新状态
        latest_data = sensor_data.last()
        if latest_data:
            analysis['statuses'] = {
                'temperature': latest_data.temperature_status,
                'humidity': latest_data.humidity_status,
                'light_intensity': latest_data.light_status,
                'soil_moisture': latest_data.soil_moisture_status,
            }
        
        return analysis
    
    def _check_rule_match(
        self,
        rule: Dict,
        data_analysis: Dict,
        plant: Plant
    ) -> bool:
        """
        检查规则是否匹配
        """
        target_param = rule['target_parameter']
        conditions = rule.get('conditions', {})
        
        # 获取参数值
        param_data = data_analysis['parameters'].get(target_param, {})
        if not param_data:
            return False
        
        latest_value = param_data.get('latest')
        mean_value = param_data.get('mean')
        
        if latest_value is None:
            return False
        
        # 检查阈值条件
        operator = conditions.get('operator', '')
        threshold = conditions.get('value', 0)
        
        # 如果有植物理想参数，使用理想参数调整阈值
        if target_param in data_analysis['species_ideal']:
            ideal = data_analysis['species_ideal'][target_param]
            if operator == '>':
                threshold = ideal.get('max', threshold)
            elif operator == '<':
                threshold = ideal.get('min', threshold)
        
        # 检查条件
        if operator == '>':
            return latest_value > threshold
        elif operator == '<':
            return latest_value < threshold
        elif operator == '>=':
            return latest_value >= threshold
        elif operator == '<=':
            return latest_value <= threshold
        elif operator == 'between':
            min_val = conditions.get('min', 0)
            max_val = conditions.get('max', 100)
            return min_val <= latest_value <= max_val
        
        return False
    
    def _create_recommendation_from_rule(
        self,
        rule: Dict,
        data_analysis: Dict,
        plant: Plant
    ) -> Dict:
        """
        从规则创建建议
        """
        template = rule.get('recommendation_template', {})
        target_param = rule['target_parameter']
        
        # 获取触发数据
        trigger_data = {}
        if target_param in data_analysis['parameters']:
            param_data = data_analysis['parameters'][target_param]
            trigger_data = {
                'parameter': target_param,
                'latest_value': param_data.get('latest'),
                'mean_value': param_data.get('mean'),
                'min_value': param_data.get('min'),
                'max_value': param_data.get('max'),
            }
        
        # 个性化描述
        description = template.get('description', '')
        if target_param in data_analysis['parameters']:
            param_data = data_analysis['parameters'][target_param]
            description += f" 当前{self._get_param_name(target_param)}: {param_data.get('latest', 'N/A')}。"
        
        return {
            'title': template.get('title', '养护建议'),
            'description': description,
            'action_items': template.get('action_items', []),
            'type': template.get('recommendation_type', 'general'),
            'priority': template.get('priority', 'medium'),
            'trigger_reason': f"触发规则: {rule.get('name', '未知规则')}",
            'trigger_data': trigger_data,
        }
    
    def _generate_from_health_prediction(
        self,
        plant: Plant
    ) -> List[Dict]:
        """
        基于健康预测生成建议
        """
        recommendations = []
        
        # 获取最新健康预测
        latest_prediction = HealthPrediction.objects.filter(
            plant=plant
        ).order_by('-prediction_date').first()
        
        if not latest_prediction:
            return recommendations
        
        # 检查健康评分
        health_score = latest_prediction.health_score
        
        if health_score < 50:
            # 健康状况较差
            recommendations.append({
                'title': '植物健康状况警告',
                'description': f"当前植物健康评分为 {health_score:.1f} 分，低于正常水平。",
                'action_items': [
                    '仔细检查植物状态',
                    '查看环境参数是否正常',
                    '检查是否有病虫害迹象',
                    '考虑调整养护方案',
                ],
                'type': 'general',
                'priority': 'high' if health_score < 30 else 'medium',
                'trigger_reason': f'健康评分过低: {health_score:.1f}',
                'trigger_data': {'health_score': health_score},
            })
        
        # 检查各因子评分
        factor_scores = [
            ('temperature_score', '温度', latest_prediction.temperature_score),
            ('humidity_score', '湿度', latest_prediction.humidity_score),
            ('light_score', '光照', latest_prediction.light_score),
            ('soil_moisture_score', '土壤湿度', latest_prediction.soil_moisture_score),
        ]
        
        for key, name, score in factor_scores:
            if score < 40:
                recommendations.append({
                    'title': f'{name}环境评分过低',
                    'description': f'{name}环境评分为 {score:.1f} 分，需要改善。',
                    'action_items': self._get_factor_improvement_suggestions(key),
                    'type': self._get_factor_type(key),
                    'priority': 'high' if score < 30 else 'medium',
                    'trigger_reason': f'{name}评分过低: {score:.1f}',
                    'trigger_data': {'score': score},
                })
        
        # 检查胁迫程度
        if latest_prediction.stress_level > 0.5:
            recommendations.append({
                'title': '植物胁迫警告',
                'description': f"植物胁迫程度为 {latest_prediction.stress_level:.1%}，需要关注。",
                'action_items': [
                    '检查所有环境参数',
                    '观察植物症状',
                    '考虑改善养护条件',
                ],
                'type': 'general',
                'priority': 'high' if latest_prediction.stress_level > 0.7 else 'medium',
                'trigger_reason': f'胁迫程度过高: {latest_prediction.stress_level:.1%}',
                'trigger_data': {'stress_level': latest_prediction.stress_level},
            })
        
        # 检查病害风险
        if latest_prediction.disease_risk > 0.4:
            recommendations.append({
                'title': '病害风险警告',
                'description': f"病害风险为 {latest_prediction.disease_risk:.1%}，需要预防。",
                'action_items': [
                    '改善通风条件',
                    '降低环境湿度',
                    '检查叶片是否有病斑',
                    '考虑预防性喷药',
                ],
                'type': 'pest_control',
                'priority': 'high' if latest_prediction.disease_risk > 0.6 else 'medium',
                'trigger_reason': f'病害风险过高: {latest_prediction.disease_risk:.1%}',
                'trigger_data': {'disease_risk': latest_prediction.disease_risk},
            })
        
        return recommendations
    
    def _generate_from_anomalies(
        self,
        plant: Plant
    ) -> List[Dict]:
        """
        基于异常检测生成建议
        """
        recommendations = []
        
        # 获取活跃的异常检测
        active_anomalies = AnomalyDetection.objects.filter(
            plant=plant,
            is_resolved=False
        ).order_by('-created_at')
        
        for anomaly in active_anomalies:
            recommendations.append({
                'title': f'{anomaly.get_anomaly_type_display()}',
                'description': anomaly.description,
                'action_items': anomaly.suggested_actions,
                'type': 'alert',
                'priority': anomaly.severity,
                'trigger_reason': f'检测到异常: {anomaly.get_anomaly_type_display()}',
                'trigger_data': {'anomaly_id': anomaly.id, 'severity': anomaly.severity},
            })
        
        return recommendations
    
    def _generate_from_alerts(
        self,
        plant: Plant
    ) -> List[Dict]:
        """
        基于传感器警报生成建议
        """
        recommendations = []
        
        # 获取活跃的传感器警报
        active_alerts = SensorAlert.objects.filter(
            sensor_device__plant=plant,
            is_active=True
        ).order_by('-created_at')
        
        for alert in active_alerts:
            recommendations.append({
                'title': f'{alert.get_alert_type_display()}',
                'description': alert.message,
                'action_items': self._get_alert_suggestions(alert.alert_type, alert),
                'type': 'alert',
                'priority': alert.alert_level,
                'trigger_reason': f'传感器警报: {alert.get_alert_type_display()}',
                'trigger_data': {'alert_id': alert.id, 'level': alert.alert_level},
            })
        
        return recommendations
    
    def _generate_from_care_history(
        self,
        plant: Plant
    ) -> List[Dict]:
        """
        基于养护历史生成建议
        """
        recommendations = []
        
        # 检查浇水历史
        from plants.models import CareLog
        
        # 最后浇水时间
        last_water = CareLog.objects.filter(
            plant=plant,
            care_type='water'
        ).order_by('-created_at').first()
        
        if last_water:
            days_since_water = (timezone.now() - last_water.created_at).days
            
            # 根据植物类型建议浇水频率
            if days_since_water >= 7:
                recommendations.append({
                    'title': '建议检查土壤湿度',
                    'description': f'距离上次浇水已过去 {days_since_water} 天，建议检查土壤湿度。',
                    'action_items': [
                        '检查土壤干湿程度',
                        '如土壤干燥请及时浇水',
                        '观察植物叶片状态',
                    ],
                    'type': 'watering',
                    'priority': 'medium',
                    'trigger_reason': f'距离上次浇水 {days_since_water} 天',
                    'trigger_data': {'days_since_water': days_since_water},
                })
        
        # 检查施肥历史
        last_fertilize = CareLog.objects.filter(
            plant=plant,
            care_type='fertilize'
        ).order_by('-created_at').first()
        
        if last_fertilize:
            days_since_fertilize = (timezone.now() - last_fertilize.created_at).days
            
            if days_since_fertilize >= 30:
                recommendations.append({
                    'title': '建议施肥',
                    'description': f'距离上次施肥已过去 {days_since_fertilize} 天，建议适时施肥。',
                    'action_items': [
                        '根据植物类型选择合适的肥料',
                        '按照说明稀释使用',
                        '避免在强光下施肥',
                    ],
                    'type': 'fertilizing',
                    'priority': 'low',
                    'trigger_reason': f'距离上次施肥 {days_since_fertilize} 天',
                    'trigger_data': {'days_since_fertilize': days_since_fertilize},
                })
        
        return recommendations
    
    def _get_param_name(self, param: str) -> str:
        """
        获取参数名称
        """
        names = {
            'temperature': '温度',
            'humidity': '湿度',
            'light_intensity': '光照强度',
            'soil_moisture': '土壤湿度',
            'soil_ph': '土壤PH',
        }
        return names.get(param, param)
    
    def _get_factor_type(self, factor: str) -> str:
        """
        获取因子对应的建议类型
        """
        types = {
            'temperature_score': 'temperature',
            'humidity_score': 'humidity',
            'light_score': 'lighting',
            'soil_moisture_score': 'watering',
        }
        return types.get(factor, 'general')
    
    def _get_factor_improvement_suggestions(self, factor: str) -> List[str]:
        """
        获取因子改善建议
        """
        suggestions = {
            'temperature_score': [
                '将植物移至温度适宜的位置',
                '检查空调或加热器设置',
                '避免门窗打开导致温度波动',
                '考虑使用温度调节器',
            ],
            'humidity_score': [
                '使用加湿器增加湿度',
                '或将植物放置在湿度较高的位置',
                '定期喷水增湿',
                '检查是否有通风设备导致湿度过低',
            ],
            'light_score': [
                '将植物移至光照更好的位置',
                '考虑使用补光灯',
                '清理窗户或遮挡物',
                '调整植物摆放位置',
            ],
            'soil_moisture_score': [
                '检查土壤干湿程度',
                '调整浇水频率',
                '检查排水孔是否堵塞',
                '考虑更换盆土',
            ],
        }
        return suggestions.get(factor, ['检查环境参数并调整'])
    
    def _get_alert_suggestions(self, alert_type: str, alert) -> List[str]:
        """
        获取警报对应的建议
        """
        suggestions = {
            'temperature': [
                '检查环境温度',
                '移至温度适宜的位置',
                '检查温控设备',
            ],
            'humidity': [
                '调整环境湿度',
                '使用加湿器或除湿器',
                '改善通风条件',
            ],
            'light': [
                '调整光照条件',
                '移动植物位置',
                '考虑使用补光灯或遮阳',
            ],
            'soil_moisture': [
                '检查土壤湿度',
                '调整浇水频率',
                '检查排水情况',
            ],
            'battery': [
                '检查传感器设备电池',
                '及时充电或更换电池',
            ],
            'device_offline': [
                '检查传感器设备连接',
                '重启设备',
                '检查网络连接',
            ],
        }
        return suggestions.get(alert_type, ['请检查相关参数并采取措施'])
    
    def generate_daily_summary(
        self,
        user
    ) -> Optional[DailySummary]:
        """
        生成用户的每日汇总
        
        Args:
            user: 用户对象
        
        Returns:
            DailySummary对象或None
        """
        today = timezone.now().date()
        
        # 检查是否已生成今天的汇总
        existing = DailySummary.objects.filter(
            user=user,
            summary_date=today
        ).first()
        
        if existing:
            return existing
        
        # 获取今天活跃的建议
        active_recommendations = CareRecommendation.objects.filter(
            user=user,
            is_active=True,
            created_at__gte=timezone.make_aware(datetime.combine(today, datetime.min.time())),
            created_at__lte=timezone.make_aware(datetime.combine(today, datetime.max.time())),
        )
        
        if not active_recommendations.exists():
            return None
        
        # 统计信息
        type_distribution = {}
        critical_count = 0
        high_count = 0
        medium_count = 0
        low_count = 0
        
        for rec in active_recommendations:
            # 类型统计
            rec_type = rec.recommendation_type
            if rec_type not in type_distribution:
                type_distribution[rec_type] = 0
            type_distribution[rec_type] += 1
            
            # 优先级统计
            if rec.priority == 'critical':
                critical_count += 1
            elif rec.priority == 'high':
                high_count += 1
            elif rec.priority == 'medium':
                medium_count += 1
            elif rec.priority == 'low':
                low_count += 1
        
        # 生成汇总内容
        summary_content = self._generate_summary_content(
            active_recommendations,
            critical_count,
            high_count
        )
        
        # 创建汇总
        summary = DailySummary.objects.create(
            user=user,
            summary_date=today,
            total_recommendations=active_recommendations.count(),
            critical_count=critical_count,
            high_count=high_count,
            medium_count=medium_count,
            low_count=low_count,
            type_distribution=type_distribution,
            summary_content=summary_content,
            recommendation_ids=list(active_recommendations.values_list('id', flat=True)),
        )
        
        return summary
    
    def _generate_summary_content(
        self,
        recommendations,
        critical_count: int,
        high_count: int
    ) -> str:
        """
        生成汇总内容
        """
        content = f"## 今日养护汇总\n\n"
        content += f"**总建议数**: {recommendations.count()}\n\n"
        
        if critical_count > 0:
            content += f"### ⚠️ 紧急事项 ({critical_count}项)\n"
            for rec in recommendations.filter(priority='critical')[:5]:
                content += f"- **{rec.title}**: {rec.description[:100]}...\n"
            content += "\n"
        
        if high_count > 0:
            content += f"### 📋 重要事项 ({high_count}项)\n"
            for rec in recommendations.filter(priority='high')[:5]:
                content += f"- **{rec.title}**: {rec.description[:100]}...\n"
            content += "\n"
        
        # 添加小贴士
        content += f"### 💡 今日小贴士\n"
        content += f"- 定期检查植物状态，及时发现问题\n"
        content += f"- 保持适宜的环境条件是植物健康的关键\n"
        content += f"- 做好养护记录，便于追踪植物状况\n"
        
        return content


# 全局建议生成器实例
recommendation_generator = RecommendationGenerator()
