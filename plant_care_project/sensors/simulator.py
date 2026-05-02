"""
传感器数据模拟器
用于模拟物联网传感器数据流
"""
import random
import math
from datetime import datetime, timedelta
from django.utils import timezone
from typing import Dict, List, Optional, Tuple
from .models import SensorDevice, SensorData, SensorAlert


class SensorDataSimulator:
    """
    传感器数据模拟器类
    基于植物的理想环境参数生成真实的模拟数据
    """
    
    def __init__(self):
        # 默认环境参数范围
        self.default_ranges = {
            'temperature': {'min': 10, 'max': 35, 'ideal': 22},
            'humidity': {'min': 20, 'max': 90, 'ideal': 55},
            'light_intensity': {'min': 0, 'max': 20000, 'ideal': 5000},
            'soil_moisture': {'min': 10, 'max': 80, 'ideal': 45},
            'soil_ph': {'min': 5.0, 'max': 8.0, 'ideal': 6.5},
            'ec_value': {'min': 0.5, 'max': 3.0, 'ideal': 1.5},
        }
        
        # 噪声级别
        self.noise_level = {
            'temperature': 0.5,
            'humidity': 2.0,
            'light_intensity': 200,
            'soil_moisture': 1.5,
            'soil_ph': 0.1,
            'ec_value': 0.1,
        }
        
        # 每日波动模式
        self.daily_pattern = {
            'temperature': self._get_temperature_pattern,
            'humidity': self._get_humidity_pattern,
            'light_intensity': self._get_light_pattern,
            'soil_moisture': self._get_soil_moisture_pattern,
        }
    
    def _get_temperature_pattern(self, hour: int, day_of_year: int) -> float:
        """
        获取温度的每日模式
        基于正弦函数模拟日温变化
        """
        # 温度峰值出现在下午2-3点
        peak_hour = 14
        # 温度谷值出现在凌晨5-6点
        trough_hour = 5
        
        # 计算温度波动幅度（季节变化）
        seasonal_factor = math.sin((day_of_year - 80) * 2 * math.pi / 365)
        base_amplitude = 8 + 2 * seasonal_factor
        
        # 计算当前小时相对于峰值的角度
        angle = (hour - peak_hour) * math.pi / 12
        temperature_factor = -math.cos(angle)
        
        return temperature_factor * base_amplitude / 2
    
    def _get_humidity_pattern(self, hour: int, day_of_year: int) -> float:
        """
        获取湿度的每日模式
        湿度与温度相反，夜间高，白天低
        """
        return -self._get_temperature_pattern(hour, day_of_year) * 0.8
    
    def _get_light_pattern(self, hour: int, day_of_year: int) -> float:
        """
        获取光照的每日模式
        只有白天有光照，中午最强
        """
        # 日出日落时间（季节变化）
        sunrise_hour = 6 + 1 * math.sin((day_of_year - 80) * 2 * math.pi / 365)
        sunset_hour = 18 - 1 * math.sin((day_of_year - 80) * 2 * math.pi / 365)
        
        if hour < sunrise_hour or hour > sunset_hour:
            return 0
        
        # 光照在中午达到峰值
        peak_hour = 12
        if hour <= peak_hour:
            # 日出到中午
            factor = (hour - sunrise_hour) / (peak_hour - sunrise_hour)
        else:
            # 中午到日落
            factor = (sunset_hour - hour) / (sunset_hour - peak_hour)
        
        return factor * 15000  # 最大光照15000 lux
    
    def _get_soil_moisture_pattern(self, hour: int, day_of_year: int) -> float:
        """
        获取土壤湿度的缓慢变化模式
        土壤湿度变化较慢，主要受浇水和蒸发影响
        """
        return 0  # 土壤湿度不按日剧烈变化
    
    def generate_single_data_point(
        self,
        device: SensorDevice,
        timestamp: Optional[datetime] = None,
        introduce_anomaly: bool = False
    ) -> Dict:
        """
        生成单个传感器数据点
        
        Args:
            device: 传感器设备
            timestamp: 时间戳，如果为None则使用当前时间
            introduce_anomaly: 是否引入异常数据
        
        Returns:
            包含传感器数据的字典
        """
        if timestamp is None:
            timestamp = timezone.now()
        
        hour = timestamp.hour
        day_of_year = timestamp.timetuple().tm_yday
        
        # 获取植物的理想参数（如果设备绑定了植物）
        plant = device.plant
        species = plant.species if plant and plant.species else None
        
        data = {
            'sensor_device': device,
            'plant': plant,
            'timestamp': timestamp,
        }
        
        # 生成各传感器数据
        if device.has_temperature_sensor:
            base_temp = species.ideal_temperature_min + (species.ideal_temperature_max - species.ideal_temperature_min) / 2 if species else self.default_ranges['temperature']['ideal']
            daily_variation = self._get_temperature_pattern(hour, day_of_year)
            noise = random.uniform(-self.noise_level['temperature'], self.noise_level['temperature'])
            
            temp = base_temp + daily_variation + noise
            
            # 引入异常
            if introduce_anomaly and random.random() < 0.1:
                anomaly_type = random.choice(['too_high', 'too_low'])
                if anomaly_type == 'too_high':
                    temp = random.uniform(35, 45)
                else:
                    temp = random.uniform(-5, 10)
            
            data['temperature'] = round(temp, 2)
        
        if device.has_humidity_sensor:
            base_humidity = species.ideal_humidity_min + (species.ideal_humidity_max - species.ideal_humidity_min) / 2 if species else self.default_ranges['humidity']['ideal']
            daily_variation = self._get_humidity_pattern(hour, day_of_year)
            noise = random.uniform(-self.noise_level['humidity'], self.noise_level['humidity'])
            
            humidity = base_humidity + daily_variation + noise
            humidity = max(0, min(100, humidity))
            
            # 引入异常
            if introduce_anomaly and random.random() < 0.1:
                anomaly_type = random.choice(['too_high', 'too_low'])
                if anomaly_type == 'too_high':
                    humidity = random.uniform(90, 100)
                else:
                    humidity = random.uniform(5, 20)
            
            data['humidity'] = round(humidity, 2)
        
        if device.has_light_sensor:
            base_light = self.default_ranges['light_intensity']['ideal']
            daily_variation = self._get_light_pattern(hour, day_of_year)
            noise = random.uniform(-self.noise_level['light_intensity'], self.noise_level['light_intensity'])
            
            light = base_light * (daily_variation / 15000 if daily_variation > 0 else 0) + daily_variation + noise
            light = max(0, light)
            
            # 引入异常（光照异常可能是设备故障或遮挡）
            if introduce_anomaly and random.random() < 0.05:
                light = random.uniform(0, 100)  # 完全遮挡
            
            data['light_intensity'] = round(light, 2)
        
        if device.has_soil_moisture_sensor:
            # 土壤湿度变化较慢，使用随机游走
            base_moisture = species.ideal_soil_moisture_min + (species.ideal_soil_moisture_max - species.ideal_soil_moisture_min) / 2 if species else self.default_ranges['soil_moisture']['ideal']
            noise = random.uniform(-self.noise_level['soil_moisture'], self.noise_level['soil_moisture'])
            
            moisture = base_moisture + noise
            moisture = max(0, min(100, moisture))
            
            # 引入异常（干燥或过湿）
            if introduce_anomaly and random.random() < 0.08:
                anomaly_type = random.choice(['too_high', 'too_low'])
                if anomaly_type == 'too_high':
                    moisture = random.uniform(85, 100)
                else:
                    moisture = random.uniform(5, 15)
            
            data['soil_moisture'] = round(moisture, 2)
        
        if device.has_soil_ph_sensor:
            base_ph = self.default_ranges['soil_ph']['ideal']
            noise = random.uniform(-self.noise_level['soil_ph'], self.noise_level['soil_ph'])
            
            ph = base_ph + noise
            ph = max(3, min(10, ph))
            
            data['soil_ph'] = round(ph, 2)
        
        if device.has_ec_sensor:
            base_ec = self.default_ranges['ec_value']['ideal']
            noise = random.uniform(-self.noise_level['ec_value'], self.noise_level['ec_value'])
            
            ec = base_ec + noise
            ec = max(0, ec)
            
            data['ec_value'] = round(ec, 2)
        
        return data
    
    def generate_historical_data(
        self,
        device: SensorDevice,
        start_time: datetime,
        end_time: datetime,
        interval_minutes: int = 30,
        introduce_anomalies: bool = False
    ) -> List[SensorData]:
        """
        生成历史传感器数据
        
        Args:
            device: 传感器设备
            start_time: 开始时间
            end_time: 结束时间
            interval_minutes: 数据间隔（分钟）
            introduce_anomalies: 是否引入异常数据
        
        Returns:
            传感器数据对象列表
        """
        sensor_data_list = []
        
        current_time = start_time
        while current_time <= end_time:
            data_dict = self.generate_single_data_point(
                device=device,
                timestamp=current_time,
                introduce_anomaly=introduce_anomalies
            )
            
            # 创建SensorData对象
            sensor_data = SensorData(**data_dict)
            
            # 计算状态
            sensor_data.calculate_statuses()
            
            sensor_data_list.append(sensor_data)
            
            # 移动到下一个时间点
            current_time += timedelta(minutes=interval_minutes)
        
        return sensor_data_list
    
    def save_historical_data(
        self,
        device: SensorDevice,
        start_time: datetime,
        end_time: datetime,
        interval_minutes: int = 30,
        introduce_anomalies: bool = False
    ) -> int:
        """
        生成并保存历史传感器数据到数据库
        
        Returns:
            保存的数据条数
        """
        sensor_data_list = self.generate_historical_data(
            device=device,
            start_time=start_time,
            end_time=end_time,
            interval_minutes=interval_minutes,
            introduce_anomalies=introduce_anomalies
        )
        
        # 批量创建
        SensorData.objects.bulk_create(sensor_data_list)
        
        return len(sensor_data_list)
    
    def generate_realtime_data(self, device: SensorDevice) -> SensorData:
        """
        生成实时传感器数据并保存
        
        Returns:
            保存的SensorData对象
        """
        data_dict = self.generate_single_data_point(device=device)
        sensor_data = SensorData(**data_dict)
        sensor_data.calculate_statuses()
        sensor_data.save()
        
        # 更新设备最后活跃时间
        device.last_seen = timezone.now()
        device.status = 'active'
        device.save()
        
        return sensor_data
    
    def check_for_alerts(self, sensor_data: SensorData) -> List[SensorAlert]:
        """
        检查传感器数据是否需要生成警报
        
        Returns:
            警报对象列表
        """
        alerts = []
        plant = sensor_data.plant
        species = plant.species if plant and plant.species else None
        
        if not species:
            return alerts
        
        # 检查温度
        if sensor_data.temperature is not None:
            if sensor_data.temperature < species.ideal_temperature_min:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='temperature',
                    alert_level='warning' if sensor_data.temperature < species.ideal_temperature_min - 5 else 'info',
                    message=f"温度过低：当前 {sensor_data.temperature}°C，理想范围 {species.ideal_temperature_min}-{species.ideal_temperature_max}°C",
                    current_value=sensor_data.temperature,
                    threshold_min=species.ideal_temperature_min,
                    threshold_max=species.ideal_temperature_max,
                )
                alerts.append(alert)
            elif sensor_data.temperature > species.ideal_temperature_max:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='temperature',
                    alert_level='warning' if sensor_data.temperature > species.ideal_temperature_max + 5 else 'info',
                    message=f"温度过高：当前 {sensor_data.temperature}°C，理想范围 {species.ideal_temperature_min}-{species.ideal_temperature_max}°C",
                    current_value=sensor_data.temperature,
                    threshold_min=species.ideal_temperature_min,
                    threshold_max=species.ideal_temperature_max,
                )
                alerts.append(alert)
        
        # 检查湿度
        if sensor_data.humidity is not None:
            if sensor_data.humidity < species.ideal_humidity_min:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='humidity',
                    alert_level='info',
                    message=f"湿度过低：当前 {sensor_data.humidity}%，理想范围 {species.ideal_humidity_min}-{species.ideal_humidity_max}%",
                    current_value=sensor_data.humidity,
                    threshold_min=species.ideal_humidity_min,
                    threshold_max=species.ideal_humidity_max,
                )
                alerts.append(alert)
            elif sensor_data.humidity > species.ideal_humidity_max:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='humidity',
                    alert_level='warning' if sensor_data.humidity > 85 else 'info',
                    message=f"湿度过高：当前 {sensor_data.humidity}%，理想范围 {species.ideal_humidity_min}-{species.ideal_humidity_max}%",
                    current_value=sensor_data.humidity,
                    threshold_min=species.ideal_humidity_min,
                    threshold_max=species.ideal_humidity_max,
                )
                alerts.append(alert)
        
        # 检查土壤湿度
        if sensor_data.soil_moisture is not None:
            if sensor_data.soil_moisture < species.ideal_soil_moisture_min:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='soil_moisture',
                    alert_level='warning' if sensor_data.soil_moisture < 20 else 'info',
                    message=f"土壤湿度过低：当前 {sensor_data.soil_moisture}%，理想范围 {species.ideal_soil_moisture_min}-{species.ideal_soil_moisture_max}%，建议浇水",
                    current_value=sensor_data.soil_moisture,
                    threshold_min=species.ideal_soil_moisture_min,
                    threshold_max=species.ideal_soil_moisture_max,
                )
                alerts.append(alert)
            elif sensor_data.soil_moisture > species.ideal_soil_moisture_max:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='soil_moisture',
                    alert_level='warning' if sensor_data.soil_moisture > 80 else 'info',
                    message=f"土壤湿度过高：当前 {sensor_data.soil_moisture}%，理想范围 {species.ideal_soil_moisture_min}-{species.ideal_soil_moisture_max}%，注意排水",
                    current_value=sensor_data.soil_moisture,
                    threshold_min=species.ideal_soil_moisture_min,
                    threshold_max=species.ideal_soil_moisture_max,
                )
                alerts.append(alert)
        
        # 检查光照
        if sensor_data.light_intensity is not None and sensor_data.light_intensity > 0:
            if sensor_data.light_intensity < species.ideal_light_min:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='light',
                    alert_level='info',
                    message=f"光照不足：当前 {sensor_data.light_intensity:.0f} lux，理想范围 {species.ideal_light_min:.0f}-{species.ideal_light_max:.0f} lux",
                    current_value=sensor_data.light_intensity,
                    threshold_min=species.ideal_light_min,
                    threshold_max=species.ideal_light_max,
                )
                alerts.append(alert)
            elif sensor_data.light_intensity > species.ideal_light_max:
                alert = SensorAlert(
                    sensor_device=sensor_data.sensor_device,
                    plant=plant,
                    sensor_data=sensor_data,
                    alert_type='light',
                    alert_level='warning' if sensor_data.light_intensity > 15000 else 'info',
                    message=f"光照过强：当前 {sensor_data.light_intensity:.0f} lux，理想范围 {species.ideal_light_min:.0f}-{species.ideal_light_max:.0f} lux，注意遮阳",
                    current_value=sensor_data.light_intensity,
                    threshold_min=species.ideal_light_min,
                    threshold_max=species.ideal_light_max,
                )
                alerts.append(alert)
        
        return alerts


# 全局模拟器实例
simulator = SensorDataSimulator()
