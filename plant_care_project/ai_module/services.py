"""
AI服务模块
提供健康预测、异常检测、生长预测等核心服务
"""
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from django.utils import timezone
from django.db import transaction

from .models import HealthPrediction, AnomalyDetection, GrowthForecast
from .feature_engineering import feature_extractor
from .model_trainer import default_trainer
from sensors.models import SensorData, SensorAlert
from plants.models import Plant, PlantSpecies


class HealthPredictionService:
    """
    植物健康预测服务
    """
    
    def __init__(self, trainer=None):
        self.trainer = trainer or default_trainer
    
    def predict_plant_health(self, plant: Plant, hours_back: int = 24) -> HealthPrediction:
        """
        预测植物健康状态
        
        Args:
            plant: 植物对象
            hours_back: 回溯小时数
        
        Returns:
            HealthPrediction对象
        """
        # 提取特征
        features = feature_extractor.extract_features_for_plant(plant, hours_back)
        
        if not features:
            return self._create_empty_prediction(plant)
        
        # 使用模型预测
        health_score, prediction_details = self.trainer.predict(features)
        
        # 计算各环境因子的评分
        temperature_score = self._calculate_temperature_score(plant, features)
        humidity_score = self._calculate_humidity_score(plant, features)
        light_score = self._calculate_light_score(plant, features)
        soil_moisture_score = self._calculate_soil_moisture_score(plant, features)
        
        # 计算生长潜力和胁迫程度
        growth_potential = self._calculate_growth_potential(features)
        stress_level = self._calculate_stress_level(features)
        
        # 计算风险评估
        disease_risk = self._calculate_disease_risk(features)
        pest_risk = self._calculate_pest_risk(features)
        
        # 确定健康趋势
        health_status = self._determine_health_status(
            health_score, 
            features.get('temperature_trend_slope', 0),
            features.get('soil_moisture_trend_slope', 0)
        )
        
        # 计算置信度
        confidence = self._calculate_confidence(features)
        
        # 获取数据范围信息
        data_start_time, data_end_time, data_count = self._get_data_range(plant, hours_back)
        
        # 创建预测记录
        with transaction.atomic():
            prediction = HealthPrediction.objects.create(
                plant=plant,
                health_score=health_score,
                health_status=health_status,
                confidence=confidence,
                temperature_score=temperature_score,
                humidity_score=humidity_score,
                light_score=light_score,
                soil_moisture_score=soil_moisture_score,
                growth_potential=growth_potential,
                stress_level=stress_level,
                disease_risk=disease_risk,
                pest_risk=pest_risk,
                feature_importance=prediction_details.get('feature_importance', {}),
                prediction_details=prediction_details,
                data_start_time=data_start_time,
                data_end_time=data_end_time,
                data_points_count=data_count,
                model_type=prediction_details.get('model_type', 'RuleBased'),
                model_version=prediction_details.get('model_version', '1.0.0'),
            )
            
            # 更新植物的健康状态
            plant.update_health_score(health_score)
        
        return prediction
    
    def _create_empty_prediction(self, plant: Plant) -> HealthPrediction:
        """
        创建空预测（当没有足够数据时）
        """
        return HealthPrediction.objects.create(
            plant=plant,
            health_score=plant.health_score,
            health_status='stable',
            confidence=0.0,
            temperature_score=50.0,
            humidity_score=50.0,
            light_score=50.0,
            soil_moisture_score=50.0,
            growth_potential=0.5,
            stress_level=0.0,
            disease_risk=0.0,
            pest_risk=0.0,
            prediction_details={'note': '没有足够的传感器数据进行预测'},
            model_type='Default',
        )
    
    def _calculate_temperature_score(self, plant: Plant, features: Dict) -> float:
        """计算温度评分"""
        score = 50.0
        
        # 基于温度偏差
        if 'temperature_out_of_range_ratio' in features:
            score -= features['temperature_out_of_range_ratio'] * 40
        
        # 基于温度趋势
        if 'temperature_trend_slope' in features:
            trend = features['temperature_trend_slope']
            if abs(trend) > 1:
                score -= min(20, abs(trend) * 5)
        
        # 基于最近温度
        if 'temperature_last' in features and plant.species:
            species = plant.species
            temp = features['temperature_last']
            ideal_min = species.ideal_temperature_min
            ideal_max = species.ideal_temperature_max
            ideal_avg = (ideal_min + ideal_max) / 2
            
            deviation = abs(temp - ideal_avg)
            range_size = ideal_max - ideal_min
            
            if deviation <= range_size * 0.2:
                score += 20
            elif deviation <= range_size * 0.5:
                score += 10
            else:
                score -= min(20, (deviation - range_size * 0.5) * 5)
        
        return max(0.0, min(100.0, score))
    
    def _calculate_humidity_score(self, plant: Plant, features: Dict) -> float:
        """计算湿度评分"""
        score = 50.0
        
        if 'humidity_out_of_range_ratio' in features:
            score -= features['humidity_out_of_range_ratio'] * 30
        
        if 'humidity_last' in features:
            humidity = features['humidity_last']
            # 过高或过低的湿度都不好
            if 40 <= humidity <= 70:
                score += 30
            elif 30 <= humidity <= 80:
                score += 15
            else:
                score -= min(30, abs(humidity - 50) * 2)
        
        return max(0.0, min(100.0, score))
    
    def _calculate_light_score(self, plant: Plant, features: Dict) -> float:
        """计算光照评分"""
        score = 50.0
        
        if 'light_intensity_mean' in features:
            light = features['light_intensity_mean']
            
            # 基于光照水平的评分
            if 1000 <= light <= 10000:
                score += 30
            elif 500 <= light <= 15000:
                score += 15
            elif light < 200:
                score -= 25  # 光照严重不足
            elif light > 20000:
                score -= 20  # 光照过强
        
        return max(0.0, min(100.0, score))
    
    def _calculate_soil_moisture_score(self, plant: Plant, features: Dict) -> float:
        """计算土壤湿度评分"""
        score = 50.0
        
        if 'soil_moisture_out_of_range_ratio' in features:
            score -= features['soil_moisture_out_of_range_ratio'] * 35
        
        if 'soil_moisture_trend_slope' in features:
            trend = features['soil_moisture_trend_slope']
            if trend < -2:  # 持续变干
                score -= min(25, abs(trend) * 3)
            elif trend > 2:  # 持续变湿
                score -= min(15, abs(trend) * 2)
        
        if 'soil_moisture_last' in features:
            sm = features['soil_moisture_last']
            if 30 <= sm <= 60:
                score += 30
            elif 20 <= sm <= 70:
                score += 15
            elif sm < 15:
                score -= 30  # 严重缺水
            elif sm > 80:
                score -= 25  # 过湿
        
        return max(0.0, min(100.0, score))
    
    def _calculate_growth_potential(self, features: Dict) -> float:
        """计算生长潜力（0-1）"""
        potential = 0.5
        
        # 基于温度
        if 'temperature_mean' in features:
            temp = features['temperature_mean']
            if 18 <= temp <= 28:
                potential += 0.2
            elif 15 <= temp <= 32:
                potential += 0.1
        
        # 基于湿度
        if 'humidity_mean' in features:
            humidity = features['humidity_mean']
            if 45 <= humidity <= 65:
                potential += 0.15
            elif 40 <= humidity <= 70:
                potential += 0.1
        
        # 基于光照
        if 'light_intensity_mean' in features:
            light = features['light_intensity_mean']
            if 2000 <= light <= 8000:
                potential += 0.15
            elif 1000 <= light <= 12000:
                potential += 0.1
        
        # 基于土壤湿度
        if 'soil_moisture_mean' in features:
            sm = features['soil_moisture_mean']
            if 35 <= sm <= 55:
                potential += 0.15
            elif 25 <= sm <= 65:
                potential += 0.1
        
        return max(0.0, min(1.0, potential))
    
    def _calculate_stress_level(self, features: Dict) -> float:
        """计算胁迫程度（0-1）"""
        stress = 0.0
        
        # 温度胁迫
        if 'temperature_out_of_range_ratio' in features:
            stress += features['temperature_out_of_range_ratio'] * 0.4
        
        # 湿度胁迫
        if 'humidity_out_of_range_ratio' in features:
            stress += features['humidity_out_of_range_ratio'] * 0.3
        
        # 土壤湿度胁迫
        if 'soil_moisture_out_of_range_ratio' in features:
            stress += features['soil_moisture_out_of_range_ratio'] * 0.4
        
        # 快速温度变化
        if 'temperature_trend_slope' in features:
            trend = abs(features['temperature_trend_slope'])
            if trend > 2:
                stress += min(0.3, (trend - 2) * 0.1)
        
        return max(0.0, min(1.0, stress))
    
    def _calculate_disease_risk(self, features: Dict) -> float:
        """计算病害风险（0-1）"""
        risk = 0.0
        
        # 高湿度增加病害风险
        if 'humidity_mean' in features:
            humidity = features['humidity_mean']
            if humidity > 80:
                risk += (humidity - 80) * 0.02
        
        # 高湿度+高温显著增加风险
        if 'humidity_mean' in features and 'temperature_mean' in features:
            humidity = features['humidity_mean']
            temperature = features['temperature_mean']
            if humidity > 75 and temperature > 25:
                risk += 0.3
        
        # 土壤持续过湿
        if 'soil_moisture_mean' in features:
            sm = features['soil_moisture_mean']
            if sm > 75:
                risk += 0.2
        
        return max(0.0, min(1.0, risk))
    
    def _calculate_pest_risk(self, features: Dict) -> float:
        """计算虫害风险（0-1）"""
        risk = 0.0
        
        # 干燥环境增加某些虫害风险
        if 'humidity_mean' in features:
            humidity = features['humidity_mean']
            if humidity < 30:
                risk += (30 - humidity) * 0.015
        
        # 高温增加虫害风险
        if 'temperature_mean' in features:
            temperature = features['temperature_mean']
            if temperature > 30:
                risk += (temperature - 30) * 0.02
        
        # 植物胁迫时虫害风险增加
        if 'temperature_out_of_range_ratio' in features:
            stress = features['temperature_out_of_range_ratio']
            risk += stress * 0.2
        
        return max(0.0, min(1.0, risk))
    
    def _determine_health_status(
        self, 
        health_score: float, 
        temp_trend: float,
        sm_trend: float
    ) -> str:
        """确定健康趋势状态"""
        if health_score >= 80:
            # 健康良好
            if temp_trend > 0.5 or sm_trend > 0.5:
                return 'improving'
            elif temp_trend < -0.5 or sm_trend < -0.5:
                return 'declining'
            else:
                return 'stable'
        elif health_score >= 60:
            # 中等健康
            if temp_trend > 1 or sm_trend > 1:
                return 'improving'
            elif temp_trend < -1 or sm_trend < -1:
                return 'declining'
            else:
                return 'stable'
        elif health_score >= 40:
            # 较差健康
            if temp_trend > 1.5 or sm_trend > 1.5:
                return 'improving'
            else:
                return 'declining'
        else:
            # 危险状态
            return 'critical'
    
    def _calculate_confidence(self, features: Dict) -> float:
        """计算预测置信度"""
        confidence = 0.5
        
        # 数据点数量
        if 'data_point_count' in features:
            count = features['data_point_count']
            if count >= 100:
                confidence += 0.3
            elif count >= 50:
                confidence += 0.2
            elif count >= 20:
                confidence += 0.1
        
        # 数据时间跨度
        if 'data_time_span_hours' in features:
            span = features['data_time_span_hours']
            if span >= 24:
                confidence += 0.2
            elif span >= 12:
                confidence += 0.1
        
        return max(0.0, min(1.0, confidence))
    
    def _get_data_range(
        self, 
        plant: Plant, 
        hours_back: int
    ) -> Tuple[Optional[datetime], Optional[datetime], int]:
        """获取数据范围信息"""
        end_time = timezone.now()
        start_time = end_time - timedelta(hours=hours_back)
        
        sensor_data = SensorData.objects.filter(
            plant=plant,
            timestamp__gte=start_time,
            timestamp__lte=end_time
        ).order_by('timestamp')
        
        if not sensor_data.exists():
            return None, None, 0
        
        count = sensor_data.count()
        data_start = sensor_data.first().timestamp
        data_end = sensor_data.last().timestamp
        
        return data_start, data_end, count


class AnomalyDetectionService:
    """
    异常检测服务
    """
    
    ANOMALY_THRESHOLDS = {
        'temperature_spike': 5.0,  # 5度/小时
        'humidity_drop': 20.0,     # 20%/小时
        'light_fluctuation': 5000,  # 5000 lux/小时
        'soil_dryout': 10.0,       # 10%/小时
        'soil_overwater': 15.0,    # 15%/小时
    }
    
    def detect_anomalies(self, plant: Plant, hours_back: int = 24) -> List[AnomalyDetection]:
        """
        检测植物的异常
        
        Args:
            plant: 植物对象
            hours_back: 回溯小时数
        
        Returns:
            异常检测对象列表
        """
        anomalies = []
        
        # 获取传感器数据
        end_time = timezone.now()
        start_time = end_time - timedelta(hours=hours_back)
        
        sensor_data = SensorData.objects.filter(
            plant=plant,
            timestamp__gte=start_time,
            timestamp__lte=end_time
        ).order_by('timestamp')
        
        if sensor_data.count() < 3:
            return anomalies
        
        # 转换为数据框以便分析
        import pandas as pd
        data = []
        for sd in sensor_data:
            data.append({
                'timestamp': sd.timestamp,
                'temperature': sd.temperature,
                'humidity': sd.humidity,
                'light_intensity': sd.light_intensity,
                'soil_moisture': sd.soil_moisture,
            })
        
        df = pd.DataFrame(data)
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # 检测各种异常
        temp_anomaly = self._detect_temperature_anomaly(plant, df)
        if temp_anomaly:
            anomalies.append(temp_anomaly)
        
        humidity_anomaly = self._detect_humidity_anomaly(plant, df)
        if humidity_anomaly:
            anomalies.append(humidity_anomaly)
        
        light_anomaly = self._detect_light_anomaly(plant, df)
        if light_anomaly:
            anomalies.append(light_anomaly)
        
        soil_anomaly = self._detect_soil_moisture_anomaly(plant, df)
        if soil_anomaly:
            anomalies.append(soil_anomaly)
        
        # 保存异常
        for anomaly in anomalies:
            anomaly.save()
        
        return anomalies
    
    def _detect_temperature_anomaly(self, plant: Plant, df: pd.DataFrame) -> Optional[AnomalyDetection]:
        """检测温度异常"""
        if 'temperature' not in df.columns or df['temperature'].isna().all():
            return None
        
        temps = df['temperature'].dropna()
        if len(temps) < 3:
            return None
        
        # 计算温度变化率
        temp_diff = temps.diff()
        time_diff_hours = df['timestamp'].diff().dt.total_seconds() / 3600
        
        # 检测骤变
        if len(temp_diff) >= 1 and len(time_diff_hours) >= 1:
            temp_rate = temp_diff / time_diff_hours
            max_rate = temp_rate.abs().max()
            
            if max_rate > self.ANOMALY_THRESHOLDS['temperature_spike']:
                # 找到最大变化点
                max_idx = temp_rate.abs().idxmax()
                anomaly_point = df.iloc[max_idx]
                
                # 计算预期范围
                if plant.species:
                    species = plant.species
                    expected_min = species.ideal_temperature_min
                    expected_max = species.ideal_temperature_max
                else:
                    expected_min = 15.0
                    expected_max = 25.0
                
                return AnomalyDetection(
                    plant=plant,
                    anomaly_type='temperature_spike',
                    severity='high' if max_rate > 10 else 'medium',
                    anomaly_score=min(1.0, max_rate / 10.0),
                    description=f'检测到温度骤变，最大变化速率为 {max_rate:.1f}°C/小时',
                    affected_feature='temperature',
                    current_value=float(anomaly_point['temperature']),
                    expected_range_min=expected_min,
                    expected_range_max=expected_max,
                    suggested_actions=[
                        '检查空调或加热器设置',
                        '观察是否有设备故障',
                        '检查是否有门窗打开',
                    ],
                )
        
        # 检测持续超出范围
        if plant.species:
            species = plant.species
            out_of_range = ((temps < species.ideal_temperature_min) | (temps > species.ideal_temperature_max)).mean()
            
            if out_of_range > 0.7:  # 70%的时间超出范围
                return AnomalyDetection(
                    plant=plant,
                    anomaly_type='temperature_spike' if temps.mean() > species.ideal_temperature_max else 'temperature_spike',
                    severity='medium',
                    anomaly_score=out_of_range,
                    description=f'温度持续超出理想范围，超出比例为 {out_of_range*100:.0f}%',
                    affected_feature='temperature',
                    current_value=float(temps.mean()),
                    expected_range_min=species.ideal_temperature_min,
                    expected_range_max=species.ideal_temperature_max,
                    suggested_actions=[
                        '调整环境温度',
                        '检查温控设备',
                        '考虑移动植物位置',
                    ],
                )
        
        return None
    
    def _detect_humidity_anomaly(self, plant: Plant, df: pd.DataFrame) -> Optional[AnomalyDetection]:
        """检测湿度异常"""
        if 'humidity' not in df.columns or df['humidity'].isna().all():
            return None
        
        humidity = df['humidity'].dropna()
        if len(humidity) < 3:
            return None
        
        # 检测骤降
        hum_diff = humidity.diff()
        time_diff_hours = df['timestamp'].diff().dt.total_seconds() / 3600
        
        if len(hum_diff) >= 1 and len(time_diff_hours) >= 1:
            hum_rate = hum_diff / time_diff_hours
            min_rate = hum_rate.min()  # 找最小的（负的最大值）
            
            if min_rate < -self.ANOMALY_THRESHOLDS['humidity_drop']:
                return AnomalyDetection(
                    plant=plant,
                    anomaly_type='humidity_drop',
                    severity='medium',
                    anomaly_score=min(1.0, abs(min_rate) / 30.0),
                    description=f'检测到湿度骤降，下降速率为 {abs(min_rate):.1f}%/小时',
                    affected_feature='humidity',
                    current_value=float(humidity.iloc[-1]),
                    expected_range_min=40.0,
                    expected_range_max=70.0,
                    suggested_actions=[
                        '检查加湿器',
                        '考虑喷水增湿',
                        '检查是否有通风设备打开',
                    ],
                )
        
        # 检测持续低湿度
        if humidity.mean() < 30:
            return AnomalyDetection(
                plant=plant,
                anomaly_type='humidity_drop',
                severity='high' if humidity.mean() < 20 else 'medium',
                anomaly_score=min(1.0, (30 - humidity.mean()) / 20.0),
                description=f'湿度持续偏低，平均湿度为 {humidity.mean():.1f}%',
                affected_feature='humidity',
                current_value=float(humidity.mean()),
                expected_range_min=40.0,
                expected_range_max=70.0,
                suggested_actions=[
                    '使用加湿器',
                    '将植物放置在湿度较高的位置',
                    '定期喷水',
                ],
            )
        
        return None
    
    def _detect_light_anomaly(self, plant: Plant, df: pd.DataFrame) -> Optional[AnomalyDetection]:
        """检测光照异常"""
        if 'light_intensity' not in df.columns or df['light_intensity'].isna().all():
            return None
        
        light = df['light_intensity'].dropna()
        if len(light) < 3:
            return None
        
        # 检测光照波动
        light_diff = light.diff().abs()
        
        if len(light_diff) >= 1:
            max_diff = light_diff.max()
            
            if max_diff > self.ANOMALY_THRESHOLDS['light_fluctuation']:
                return AnomalyDetection(
                    plant=plant,
                    anomaly_type='light_fluctuation',
                    severity='medium',
                    anomaly_score=min(1.0, max_diff / 10000.0),
                    description=f'检测到光照剧烈波动，最大变化为 {max_diff:.0f} lux',
                    affected_feature='light_intensity',
                    current_value=float(light.iloc[-1]),
                    expected_range_min=1000.0,
                    expected_range_max=10000.0,
                    suggested_actions=[
                        '检查是否有遮挡物频繁移动',
                        '考虑使用稳定的人工光源',
                        '检查窗帘或百叶窗设置',
                    ],
                )
        
        # 检测持续光照不足
        daytime_light = light[light > 100]
        if len(daytime_light) > 0 and daytime_light.mean() < 500:
            return AnomalyDetection(
                plant=plant,
                anomaly_type='light_fluctuation',
                severity='medium',
                anomaly_score=min(1.0, (500 - daytime_light.mean()) / 500.0),
                description=f'光照持续不足，白天平均光照为 {daytime_light.mean():.0f} lux',
                affected_feature='light_intensity',
                current_value=float(daytime_light.mean()),
                expected_range_min=1000.0,
                expected_range_max=10000.0,
                suggested_actions=[
                    '将植物移动到光照更好的位置',
                    '考虑使用补光灯',
                    '清理窗户或遮挡物',
                ],
            )
        
        return None
    
    def _detect_soil_moisture_anomaly(self, plant: Plant, df: pd.DataFrame) -> Optional[AnomalyDetection]:
        """检测土壤湿度异常"""
        if 'soil_moisture' not in df.columns or df['soil_moisture'].isna().all():
            return None
        
        soil_moisture = df['soil_moisture'].dropna()
        if len(soil_moisture) < 3:
            return None
        
        # 检测持续变干
        sm_diff = soil_moisture.diff()
        time_diff_hours = df['timestamp'].diff().dt.total_seconds() / 3600
        
        if len(sm_diff) >= 1 and len(time_diff_hours) >= 1:
            sm_rate = sm_diff / time_diff_hours
            min_rate = sm_rate.min()
            
            if min_rate < -self.ANOMALY_THRESHOLDS['soil_dryout']:
                return AnomalyDetection(
                    plant=plant,
                    anomaly_type='soil_dryout',
                    severity='high',
                    anomaly_score=min(1.0, abs(min_rate) / 20.0),
                    description=f'检测到土壤快速变干，变干速率为 {abs(min_rate):.1f}%/小时',
                    affected_feature='soil_moisture',
                    current_value=float(soil_moisture.iloc[-1]),
                    expected_range_min=30.0,
                    expected_range_max=60.0,
                    suggested_actions=[
                        '立即浇水',
                        '检查盆土保水性',
                        '考虑添加保湿材料',
                    ],
                )
        
        # 检测持续过湿
        if soil_moisture.mean() > 75:
            return AnomalyDetection(
                plant=plant,
                anomaly_type='soil_overwater',
                severity='high' if soil_moisture.mean() > 85 else 'medium',
                anomaly_score=min(1.0, (soil_moisture.mean() - 60) / 30.0),
                description=f'土壤持续过湿，平均湿度为 {soil_moisture.mean():.1f}%',
                affected_feature='soil_moisture',
                current_value=float(soil_moisture.mean()),
                expected_range_min=30.0,
                expected_range_max=60.0,
                suggested_actions=[
                    '停止浇水',
                    '检查排水孔是否堵塞',
                    '考虑换盆改善排水',
                    '注意通风',
                ],
            )
        
        # 检测持续缺水
        if soil_moisture.mean() < 20:
            return AnomalyDetection(
                plant=plant,
                anomaly_type='soil_dryout',
                severity='high',
                anomaly_score=min(1.0, (30 - soil_moisture.mean()) / 20.0),
                description=f'土壤持续缺水，平均湿度为 {soil_moisture.mean():.1f}%',
                affected_feature='soil_moisture',
                current_value=float(soil_moisture.mean()),
                expected_range_min=30.0,
                expected_range_max=60.0,
                suggested_actions=[
                    '立即浇透水',
                    '检查盆土是否板结',
                    '调整浇水频率',
                ],
            )
        
        return None


class GrowthForecastService:
    """
    生长预测服务
    """
    
    def forecast_growth(self, plant: Plant, days: int = 7) -> Optional[GrowthForecast]:
        """
        预测植物生长
        
        Args:
            plant: 植物对象
            days: 预测天数
        
        Returns:
            GrowthForecast对象
        """
        # 获取历史生长记录
        from plants.models import GrowthRecord
        growth_records = GrowthRecord.objects.filter(
            plant=plant
        ).order_by('-record_date')[:30]
        
        if growth_records.count() < 3:
            # 没有足够的历史数据，使用环境预测
            return self._forecast_based_on_environment(plant, days)
        
        # 使用历史数据进行预测
        return self._forecast_based_on_history(plant, days, growth_records)
    
    def _forecast_based_on_environment(
        self, 
        plant: Plant, 
        days: int
    ) -> Optional[GrowthForecast]:
        """基于环境数据预测生长"""
        # 获取最近的传感器数据
        from sensors.models import SensorData
        end_time = timezone.now()
        start_time = end_time - timedelta(hours=72)
        
        sensor_data = SensorData.objects.filter(
            plant=plant,
            timestamp__gte=start_time,
            timestamp__lte=end_time
        )
        
        if not sensor_data.exists():
            return None
        
        # 计算平均环境参数
        env_params = {
            'temperature': sensor_data.exclude(temperature__isnull=True).aggregate(
                avg=models.Avg('temperature')
            )['avg'] or 22,
            'humidity': sensor_data.exclude(humidity__isnull=True).aggregate(
                avg=models.Avg('humidity')
            )['avg'] or 55,
            'light': sensor_data.exclude(light_intensity__isnull=True).aggregate(
                avg=models.Avg('light_intensity')
            )['avg'] or 5000,
            'soil_moisture': sensor_data.exclude(soil_moisture__isnull=True).aggregate(
                avg=models.Avg('soil_moisture')
            )['avg'] or 45,
        }
        
        # 基于环境参数计算生长潜力
        growth_rate = self._calculate_growth_rate_from_env(env_params, plant)
        
        # 构建预测详情
        forecast_details = []
        current_date = timezone.now().date()
        
        for i in range(days):
            forecast_date = current_date + timedelta(days=i+1)
            
            # 简单的线性预测
            predicted_height = growth_rate * (i + 1)
            
            forecast_details.append({
                'day': i + 1,
                'date': forecast_date.isoformat(),
                'predicted_height': float(predicted_height),
                'predicted_lower': float(predicted_height * 0.7),
                'predicted_upper': float(predicted_height * 1.3),
            })
        
        from django.db import models
        
        return GrowthForecast(
            plant=plant,
            forecast_period_days=days,
            forecast_date=current_date,
            predicted_growth_rate=growth_rate,
            prediction_lower=growth_rate * days * 0.7,
            prediction_upper=growth_rate * days * 1.3,
            environmental_factors=env_params,
            model_type='EnvironmentBased',
            confidence=0.5,
            forecast_details=forecast_details,
        )
    
    def _forecast_based_on_history(
        self, 
        plant: Plant, 
        days: int,
        growth_records
    ) -> GrowthForecast:
        """基于历史数据预测生长"""
        import pandas as pd
        import numpy as np
        
        # 准备数据
        data = []
        for record in growth_records:
            if record.height is not None:
                data.append({
                    'date': record.record_date,
                    'height': record.height,
                })
        
        if len(data) < 3:
            return self._forecast_based_on_environment(plant, days)
        
        df = pd.DataFrame(data)
        df = df.sort_values('date').reset_index(drop=True)
        
        # 计算天数差
        df['days'] = (df['date'] - df['date'].iloc[0]).dt.days
        
        # 简单的线性回归预测
        X = df['days'].values.reshape(-1, 1)
        y = df['height'].values
        
        from sklearn.linear_model import LinearRegression
        
        model = LinearRegression()
        model.fit(X, y)
        
        # 计算生长速率（每天）
        growth_rate = model.coef_[0]
        
        # 预测未来天数
        current_days = df['days'].iloc[-1]
        forecast_days = np.array([current_days + i + 1 for i in range(days)]).reshape(-1, 1)
        
        predictions = model.predict(forecast_days)
        
        # 构建预测详情
        forecast_details = []
        current_date = timezone.now().date()
        
        for i in range(days):
            forecast_date = current_date + timedelta(days=i+1)
            
            forecast_details.append({
                'day': i + 1,
                'date': forecast_date.isoformat(),
                'predicted_height': float(predictions[i]),
                'predicted_lower': float(predictions[i] * 0.85),
                'predicted_upper': float(predictions[i] * 1.15),
            })
        
        # 计算R²作为置信度
        r2 = model.score(X, y)
        
        return GrowthForecast(
            plant=plant,
            forecast_period_days=days,
            forecast_date=current_date,
            predicted_height=float(predictions[-1]) if len(predictions) > 0 else None,
            predicted_growth_rate=float(growth_rate),
            prediction_lower=float(predictions[-1] * 0.85) if len(predictions) > 0 else None,
            prediction_upper=float(predictions[-1] * 1.15) if len(predictions) > 0 else None,
            historical_data_points=len(df),
            model_type='LinearRegression',
            confidence=float(r2 * 0.8 + 0.1),
            forecast_details=forecast_details,
        )
    
    def _calculate_growth_rate_from_env(
        self, 
        env_params: Dict, 
        plant: Plant
    ) -> float:
        """从环境参数计算生长速率"""
        base_rate = 0.1  # 基础生长速率（cm/天）
        
        # 温度影响
        temp = env_params.get('temperature', 22)
        if 18 <= temp <= 28:
            temp_factor = 1.0
        elif 15 <= temp <= 32:
            temp_factor = 0.8
        else:
            temp_factor = 0.5
        
        # 湿度影响
        humidity = env_params.get('humidity', 55)
        if 45 <= humidity <= 65:
            humidity_factor = 1.0
        elif 40 <= humidity <= 70:
            humidity_factor = 0.8
        else:
            humidity_factor = 0.5
        
        # 光照影响
        light = env_params.get('light', 5000)
        if 2000 <= light <= 8000:
            light_factor = 1.0
        elif 1000 <= light <= 12000:
            light_factor = 0.8
        else:
            light_factor = 0.5
        
        # 土壤湿度影响
        sm = env_params.get('soil_moisture', 45)
        if 35 <= sm <= 55:
            sm_factor = 1.0
        elif 25 <= sm <= 65:
            sm_factor = 0.8
        else:
            sm_factor = 0.5
        
        # 综合因子
        combined_factor = temp_factor * humidity_factor * light_factor * sm_factor
        
        return base_rate * combined_factor


# 全局服务实例
health_prediction_service = HealthPredictionService()
anomaly_detection_service = AnomalyDetectionService()
growth_forecast_service = GrowthForecastService()
