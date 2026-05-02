"""
特征工程模块
用于从传感器数据中提取用于机器学习模型的特征
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
from django.utils import timezone
from sensors.models import SensorData


class FeatureExtractor:
    """
    特征提取器类
    从传感器时序数据中提取统计特征、趋势特征和时域特征
    """
    
    def __init__(self):
        # 特征配置
        self.features_config = {
            'temperature': {
                'use_stats': True,
                'use_trend': True,
                'use_derivatives': True,
            },
            'humidity': {
                'use_stats': True,
                'use_trend': True,
                'use_derivatives': True,
            },
            'light_intensity': {
                'use_stats': True,
                'use_trend': True,
                'use_derivatives': True,
            },
            'soil_moisture': {
                'use_stats': True,
                'use_trend': True,
                'use_derivatives': True,
            },
            'soil_ph': {
                'use_stats': True,
                'use_trend': False,
                'use_derivatives': False,
            },
            'ec_value': {
                'use_stats': True,
                'use_trend': False,
                'use_derivatives': False,
            },
        }
        
        # 时间窗口配置（分钟）
        self.time_windows = {
            'short': 60,      # 1小时
            'medium': 360,    # 6小时
            'long': 1440,     # 24小时
        }
    
    def extract_features_from_sensor_data(
        self,
        sensor_data_list: List[SensorData],
        plant_ideal_params: Optional[Dict] = None
    ) -> Dict:
        """
        从传感器数据列表中提取特征
        
        Args:
            sensor_data_list: 传感器数据对象列表
            plant_ideal_params: 植物理想环境参数字典
        
        Returns:
            包含所有特征的字典
        """
        if not sensor_data_list:
            return {}
        
        # 转换为DataFrame
        df = self._convert_to_dataframe(sensor_data_list)
        
        if df.empty:
            return {}
        
        features = {}
        
        # 提取各传感器的统计特征
        for feature_name, config in self.features_config.items():
            if feature_name not in df.columns:
                continue
            
            series = df[feature_name].dropna()
            if series.empty:
                continue
            
            if config['use_stats']:
                stats_features = self._extract_statistical_features(series, feature_name)
                features.update(stats_features)
            
            if config['use_trend'] and len(series) >= 5:
                trend_features = self._extract_trend_features(series, df['timestamp'], feature_name)
                features.update(trend_features)
            
            if config['use_derivatives'] and len(series) >= 3:
                derivative_features = self._extract_derivative_features(series, feature_name)
                features.update(derivative_features)
        
        # 提取与理想参数的偏差特征
        if plant_ideal_params:
            deviation_features = self._extract_deviation_features(
                df, 
                plant_ideal_params
            )
            features.update(deviation_features)
        
        # 提取时间特征
        time_features = self._extract_time_features(df['timestamp'])
        features.update(time_features)
        
        # 提取环境组合特征
        combination_features = self._extract_combination_features(df)
        features.update(combination_features)
        
        return features
    
    def _convert_to_dataframe(self, sensor_data_list: List[SensorData]) -> pd.DataFrame:
        """
        将传感器数据列表转换为pandas DataFrame
        """
        data = []
        for sd in sensor_data_list:
            data.append({
                'timestamp': sd.timestamp,
                'temperature': sd.temperature,
                'humidity': sd.humidity,
                'light_intensity': sd.light_intensity,
                'soil_moisture': sd.soil_moisture,
                'soil_ph': sd.soil_ph,
                'ec_value': sd.ec_value,
                'temperature_status': sd.temperature_status,
                'humidity_status': sd.humidity_status,
                'light_status': sd.light_status,
                'soil_moisture_status': sd.soil_moisture_status,
            })
        
        df = pd.DataFrame(data)
        if not df.empty:
            df = df.sort_values('timestamp').reset_index(drop=True)
        
        return df
    
    def _extract_statistical_features(self, series: pd.Series, prefix: str) -> Dict:
        """
        提取统计特征
        """
        features = {}
        
        # 基础统计
        features[f'{prefix}_mean'] = series.mean()
        features[f'{prefix}_std'] = series.std()
        features[f'{prefix}_min'] = series.min()
        features[f'{prefix}_max'] = series.max()
        features[f'{prefix}_median'] = series.median()
        features[f'{prefix}_q25'] = series.quantile(0.25)
        features[f'{prefix}_q75'] = series.quantile(0.75)
        
        # 范围和变化
        features[f'{prefix}_range'] = features[f'{prefix}_max'] - features[f'{prefix}_min']
        features[f'{prefix}_iqr'] = features[f'{prefix}_q75'] - features[f'{prefix}_q25']
        
        # 分布特征
        features[f'{prefix}_skewness'] = series.skew() if len(series) >= 3 else 0
        features[f'{prefix}_kurtosis'] = series.kurtosis() if len(series) >= 4 else 0
        
        # 最近值特征
        if len(series) >= 1:
            features[f'{prefix}_last'] = series.iloc[-1]
        if len(series) >= 2:
            features[f'{prefix}_last_diff'] = series.iloc[-1] - series.iloc[-2]
        
        return features
    
    def _extract_trend_features(
        self, 
        series: pd.Series, 
        timestamps: pd.Series, 
        prefix: str
    ) -> Dict:
        """
        提取趋势特征（使用线性回归斜率）
        """
        features = {}
        
        try:
            # 转换时间为数值（小时）
            time_values = (timestamps - timestamps.iloc[0]).dt.total_seconds() / 3600
            
            # 线性回归
            if len(time_values) >= 2:
                X = np.column_stack([np.ones(len(time_values)), time_values])
                y = series.values
                
                # 使用最小二乘法
                coeffs, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
                
                features[f'{prefix}_trend_slope'] = coeffs[1]  # 斜率（每小时变化）
                features[f'{prefix}_trend_intercept'] = coeffs[0]
                
                # 计算R²
                y_pred = X @ coeffs
                ss_total = np.sum((y - y.mean()) ** 2)
                ss_residual = np.sum((y - y_pred) ** 2)
                features[f'{prefix}_trend_r2'] = 1 - (ss_residual / ss_total) if ss_total > 0 else 0
                
                # 计算最近趋势（最近5个点）
                if len(series) >= 5:
                    recent_series = series.iloc[-5:]
                    recent_time = time_values.iloc[-5:]
                    
                    X_recent = np.column_stack([np.ones(len(recent_time)), recent_time])
                    coeffs_recent, _, _, _ = np.linalg.lstsq(X_recent, recent_series.values, rcond=None)
                    
                    features[f'{prefix}_recent_trend'] = coeffs_recent[1]
                
        except Exception as e:
            features[f'{prefix}_trend_slope'] = 0
            features[f'{prefix}_trend_intercept'] = 0
            features[f'{prefix}_trend_r2'] = 0
            features[f'{prefix}_recent_trend'] = 0
        
        return features
    
    def _extract_derivative_features(self, series: pd.Series, prefix: str) -> Dict:
        """
        提取导数特征（变化率）
        """
        features = {}
        
        if len(series) < 2:
            return features
        
        # 一阶差分
        diff = series.diff().dropna()
        
        features[f'{prefix}_diff_mean'] = diff.mean()
        features[f'{prefix}_diff_std'] = diff.std()
        features[f'{prefix}_diff_abs_mean'] = diff.abs().mean()
        features[f'{prefix}_diff_max_abs'] = diff.abs().max()
        
        # 变化方向
        features[f'{prefix}_increasing_count'] = (diff > 0).sum()
        features[f'{prefix}_decreasing_count'] = (diff < 0).sum()
        
        # 波动特征
        if len(diff) >= 2:
            second_diff = diff.diff().dropna()
            features[f'{prefix}_second_diff_mean'] = second_diff.mean()
            features[f'{prefix}_second_diff_std'] = second_diff.std()
        
        return features
    
    def _extract_deviation_features(
        self, 
        df: pd.DataFrame, 
        ideal_params: Dict
    ) -> Dict:
        """
        提取与理想参数的偏差特征
        """
        features = {}
        
        # 温度偏差
        if 'temperature' in df.columns and 'temperature' in ideal_params:
            temp_ideal = ideal_params['temperature']
            temp = df['temperature'].dropna()
            if not temp.empty:
                deviation = temp - temp_ideal['ideal']
                features['temperature_deviation_mean'] = deviation.mean()
                features['temperature_deviation_abs_mean'] = deviation.abs().mean()
                features['temperature_deviation_max_abs'] = deviation.abs().max()
                
                # 超出范围的时间比例
                out_of_range = ((temp < temp_ideal['min']) | (temp > temp_ideal['max'])).mean()
                features['temperature_out_of_range_ratio'] = out_of_range
        
        # 湿度偏差
        if 'humidity' in df.columns and 'humidity' in ideal_params:
            humidity_ideal = ideal_params['humidity']
            humidity = df['humidity'].dropna()
            if not humidity.empty:
                deviation = humidity - humidity_ideal['ideal']
                features['humidity_deviation_mean'] = deviation.mean()
                features['humidity_deviation_abs_mean'] = deviation.abs().mean()
                features['humidity_deviation_max_abs'] = deviation.abs().max()
                
                out_of_range = ((humidity < humidity_ideal['min']) | (humidity > humidity_ideal['max'])).mean()
                features['humidity_out_of_range_ratio'] = out_of_range
        
        # 土壤湿度偏差
        if 'soil_moisture' in df.columns and 'soil_moisture' in ideal_params:
            sm_ideal = ideal_params['soil_moisture']
            sm = df['soil_moisture'].dropna()
            if not sm.empty:
                deviation = sm - sm_ideal['ideal']
                features['soil_moisture_deviation_mean'] = deviation.mean()
                features['soil_moisture_deviation_abs_mean'] = deviation.abs().mean()
                
                out_of_range = ((sm < sm_ideal['min']) | (sm > sm_ideal['max'])).mean()
                features['soil_moisture_out_of_range_ratio'] = out_of_range
        
        return features
    
    def _extract_time_features(self, timestamps: pd.Series) -> Dict:
        """
        提取时间特征
        """
        features = {}
        
        if timestamps.empty:
            return features
        
        # 数据时间跨度（小时）
        time_span = (timestamps.iloc[-1] - timestamps.iloc[0]).total_seconds() / 3600
        features['data_time_span_hours'] = time_span
        
        # 数据点数量
        features['data_point_count'] = len(timestamps)
        
        # 数据采样间隔（分钟）
        if len(timestamps) >= 2:
            intervals = timestamps.diff().dropna().dt.total_seconds() / 60
            features['sampling_interval_mean_minutes'] = intervals.mean()
            features['sampling_interval_std_minutes'] = intervals.std()
        
        # 时间特征（最近数据点的小时、星期几等）
        last_ts = timestamps.iloc[-1]
        features['hour_of_day'] = last_ts.hour
        features['day_of_week'] = last_ts.dayofweek
        features['is_night'] = 1 if (last_ts.hour < 6 or last_ts.hour >= 20) else 0
        features['is_workday'] = 1 if last_ts.dayofweek < 5 else 0
        
        return features
    
    def _extract_combination_features(self, df: pd.DataFrame) -> Dict:
        """
        提取环境组合特征
        """
        features = {}
        
        # 温湿度组合（闷热指数）
        if 'temperature' in df.columns and 'humidity' in df.columns:
            temp = df['temperature'].dropna()
            humidity = df['humidity'].dropna()
            
            if not temp.empty and not humidity.empty:
                # 计算闷热指数
                heat_index = temp + 0.5555 * (6.11 * np.exp(5417.7530 * (1/273.16 - 1/(273.15 + temp))) * (humidity/100) - 10)
                
                features['heat_index_mean'] = heat_index.mean()
                features['heat_index_max'] = heat_index.max()
                
                # 温湿度乘积（用于某些植物的生长分析）
                temp_humidity_product = temp * humidity
                features['temp_humidity_product_mean'] = temp_humidity_product.mean()
        
        # 光照温度交互
        if 'light_intensity' in df.columns and 'temperature' in df.columns:
            light = df['light_intensity'].dropna()
            temp = df['temperature'].dropna()
            
            if not light.empty and not temp.empty:
                # 白天温度和光照的关系
                day_mask = light > 100  # 定义白天为光照>100lux
                if day_mask.sum() > 0:
                    day_temp = temp[day_mask]
                    features['daytime_temperature_mean'] = day_temp.mean()
                    features['daytime_light_mean'] = light[day_mask].mean()
        
        return features
    
    def extract_features_for_plant(
        self,
        plant,
        hours_back: int = 24
    ) -> Dict:
        """
        为特定植物提取特征
        
        Args:
            plant: 植物对象
            hours_back: 回溯小时数
        
        Returns:
            特征字典
        """
        from django.utils import timezone
        
        end_time = timezone.now()
        start_time = end_time - timedelta(hours=hours_back)
        
        # 获取传感器数据
        sensor_data = SensorData.objects.filter(
            plant=plant,
            timestamp__gte=start_time,
            timestamp__lte=end_time
        ).order_by('timestamp')
        
        if not sensor_data.exists():
            return {}
        
        # 获取植物理想参数
        ideal_params = {}
        if plant.species:
            species = plant.species
            ideal_params = {
                'temperature': {
                    'min': species.ideal_temperature_min,
                    'max': species.ideal_temperature_max,
                    'ideal': (species.ideal_temperature_min + species.ideal_temperature_max) / 2
                },
                'humidity': {
                    'min': species.ideal_humidity_min,
                    'max': species.ideal_humidity_max,
                    'ideal': (species.ideal_humidity_min + species.ideal_humidity_max) / 2
                },
                'soil_moisture': {
                    'min': species.ideal_soil_moisture_min,
                    'max': species.ideal_soil_moisture_max,
                    'ideal': (species.ideal_soil_moisture_min + species.ideal_soil_moisture_max) / 2
                },
            }
        
        # 提取特征
        features = self.extract_features_from_sensor_data(
            list(sensor_data),
            plant_ideal_params=ideal_params
        )
        
        return features


# 全局特征提取器实例
feature_extractor = FeatureExtractor()
