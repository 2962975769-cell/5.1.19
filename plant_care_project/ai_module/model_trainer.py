"""
机器学习模型训练器
使用Scikit-learn构建轻量级回归模型进行植物健康预测
"""
import numpy as np
import pandas as pd
import pickle
import os
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from pathlib import Path
import json

from django.utils import timezone
from django.conf import settings

from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge, Lasso, ElasticNet
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
from sklearn.feature_selection import SelectFromModel

from .models import ModelTrainingRecord
from .feature_engineering import feature_extractor
from sensors.models import SensorData
from plants.models import Plant


class ModelTrainer:
    """
    机器学习模型训练器类
    支持多种回归模型，包含自动超参数调优和模型评估
    """
    
    MODEL_TYPES = {
        'RandomForest': RandomForestRegressor,
        'GradientBoosting': GradientBoostingRegressor,
        'Ridge': Ridge,
        'Lasso': Lasso,
        'ElasticNet': ElasticNet,
    }
    
    DEFAULT_HYPERPARAMS = {
        'RandomForest': {
            'n_estimators': [100, 200],
            'max_depth': [None, 10, 20],
            'min_samples_split': [2, 5],
            'min_samples_leaf': [1, 2],
            'max_features': ['sqrt', 'log2', None],
        },
        'GradientBoosting': {
            'n_estimators': [100, 200],
            'learning_rate': [0.01, 0.1],
            'max_depth': [3, 5],
            'min_samples_split': [2, 5],
        },
        'Ridge': {
            'alpha': [0.1, 1.0, 10.0],
            'fit_intercept': [True, False],
        },
        'Lasso': {
            'alpha': [0.01, 0.1, 1.0],
            'fit_intercept': [True, False],
        },
        'ElasticNet': {
            'alpha': [0.01, 0.1, 1.0],
            'l1_ratio': [0.2, 0.5, 0.8],
            'fit_intercept': [True, False],
        },
    }
    
    def __init__(self, model_type: str = 'RandomForest'):
        """
        初始化模型训练器
        
        Args:
            model_type: 模型类型，可选值：'RandomForest', 'GradientBoosting', 'Ridge', 'Lasso', 'ElasticNet'
        """
        self.model_type = model_type
        self.model_class = self.MODEL_TYPES.get(model_type, RandomForestRegressor)
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = []
        self.model_version = '1.0.0'
        self.training_record = None
        
        # 模型保存路径
        self.model_dir = Path(settings.BASE_DIR) / 'ai_module' / 'models'
        self.model_dir.mkdir(parents=True, exist_ok=True)
    
    def prepare_training_data(
        self,
        plants: List[Plant],
        hours_back: int = 168  # 7天
    ) -> Tuple[pd.DataFrame, pd.Series, List]:
        """
        准备训练数据
        
        Args:
            plants: 植物列表
            hours_back: 回溯小时数
        
        Returns:
            (特征DataFrame, 目标Series, 特征名称列表)
        """
        all_features = []
        all_targets = []
        
        for plant in plants:
            # 提取特征
            features = feature_extractor.extract_features_for_plant(plant, hours_back)
            
            if not features:
                continue
            
            # 目标变量：使用植物当前健康评分或计算健康评分
            target = self._calculate_health_score(plant, features)
            
            all_features.append(features)
            all_targets.append(target)
        
        if not all_features:
            return pd.DataFrame(), pd.Series(), []
        
        # 转换为DataFrame
        X = pd.DataFrame(all_features)
        y = pd.Series(all_targets)
        
        # 填充缺失值
        X = X.fillna(X.mean())
        
        # 存储特征名称
        self.feature_names = X.columns.tolist()
        
        return X, y, self.feature_names
    
    def _calculate_health_score(self, plant: Plant, features: Dict) -> float:
        """
        计算健康评分（用于作为训练目标）
        基于环境参数与理想范围的偏差计算
        """
        if plant.species:
            species = plant.species
            
            # 基于特征计算健康评分
            score = 100.0
            
            # 温度偏差惩罚
            if 'temperature_out_of_range_ratio' in features:
                score -= features['temperature_out_of_range_ratio'] * 30
            
            # 湿度偏差惩罚
            if 'humidity_out_of_range_ratio' in features:
                score -= features['humidity_out_of_range_ratio'] * 20
            
            # 土壤湿度偏差惩罚
            if 'soil_moisture_out_of_range_ratio' in features:
                score -= features['soil_moisture_out_of_range_ratio'] * 25
            
            # 温度趋势惩罚
            if 'temperature_trend_slope' in features:
                trend = features['temperature_trend_slope']
                if abs(trend) > 2:  # 每小时变化超过2度
                    score -= min(15, abs(trend) * 3)
            
            # 土壤湿度趋势惩罚（如果持续下降）
            if 'soil_moisture_trend_slope' in features:
                trend = features['soil_moisture_trend_slope']
                if trend < -5:  # 持续变干
                    score -= min(20, abs(trend) * 2)
            
            # 光照异常惩罚
            if 'light_intensity_mean' in features:
                light = features['light_intensity_mean']
                if light < 500:  # 光照不足
                    score -= 10
            
            return max(0, min(100, score))
        
        return plant.health_score if plant.health_score else 70.0
    
    def train(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        use_grid_search: bool = False,
        test_size: float = 0.2,
        random_state: int = 42
    ) -> Dict:
        """
        训练模型
        
        Args:
            X: 特征DataFrame
            y: 目标Series
            use_grid_search: 是否使用网格搜索调优
            test_size: 测试集比例
            random_state: 随机种子
        
        Returns:
            训练结果字典
        """
        # 创建训练记录
        self.training_record = ModelTrainingRecord.objects.create(
            model_name='PlantHealthPredictor',
            model_version=self.model_version,
            model_type=self.model_type,
            status='running',
            training_samples=len(X) - int(len(X) * test_size),
            validation_samples=int(len(X) * test_size),
            feature_count=len(X.columns),
        )
        
        try:
            from django.utils import timezone
            self.training_record.started_at = timezone.now()
            self.training_record.save()
            
            # 数据划分
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=test_size, random_state=random_state
            )
            
            # 特征标准化
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # 模型初始化
            if use_grid_search and self.model_type in self.DEFAULT_HYPERPARAMS:
                # 使用网格搜索
                base_model = self.model_class(random_state=random_state)
                param_grid = self.DEFAULT_HYPERPARAMS[self.model_type]
                
                grid_search = GridSearchCV(
                    base_model,
                    param_grid,
                    cv=5,
                    scoring='r2',
                    n_jobs=-1,
                    verbose=1
                )
                
                grid_search.fit(X_train_scaled, y_train)
                
                self.model = grid_search.best_estimator_
                self.training_record.hyperparameters = grid_search.best_params_
            else:
                # 使用默认参数
                if self.model_type in ['RandomForest', 'GradientBoosting']:
                    self.model = self.model_class(
                        n_estimators=100,
                        max_depth=10,
                        random_state=random_state
                    )
                else:
                    self.model = self.model_class(alpha=1.0)
                
                self.model.fit(X_train_scaled, y_train)
                self.training_record.hyperparameters = self.model.get_params() if hasattr(self.model, 'get_params') else {}
            
            # 模型评估
            y_train_pred = self.model.predict(X_train_scaled)
            y_test_pred = self.model.predict(X_test_scaled)
            
            train_mse = mean_squared_error(y_train, y_train_pred)
            train_r2 = r2_score(y_train, y_train_pred)
            val_mse = mean_squared_error(y_test, y_test_pred)
            val_r2 = r2_score(y_test, y_test_pred)
            
            # 特征重要性
            feature_importance = {}
            if hasattr(self.model, 'feature_importances_'):
                importance = self.model.feature_importances_
                feature_importance = dict(zip(self.feature_names, importance.tolist()))
            elif hasattr(self.model, 'coef_'):
                importance = np.abs(self.model.coef_)
                feature_importance = dict(zip(self.feature_names, importance.tolist()))
            
            # 更新训练记录
            self.training_record.train_mse = float(train_mse)
            self.training_record.train_r2 = float(train_r2)
            self.training_record.val_mse = float(val_mse)
            self.training_record.val_r2 = float(val_r2)
            self.training_record.feature_importance = feature_importance
            self.training_record.status = 'completed'
            self.training_record.completed_at = timezone.now()
            
            if self.training_record.started_at and self.training_record.completed_at:
                duration = (self.training_record.completed_at - self.training_record.started_at).total_seconds()
                self.training_record.training_duration_seconds = duration
            
            self.training_record.save()
            
            # 保存模型
            self._save_model()
            
            return {
                'success': True,
                'train_mse': float(train_mse),
                'train_r2': float(train_r2),
                'val_mse': float(val_mse),
                'val_r2': float(val_r2),
                'feature_importance': feature_importance,
            }
            
        except Exception as e:
            self.training_record.status = 'failed'
            self.training_record.error_message = str(e)
            self.training_record.save()
            raise
    
    def _save_model(self):
        """
        保存模型到文件
        """
        model_data = {
            'model': self.model,
            'scaler': self.scaler,
            'feature_names': self.feature_names,
            'model_type': self.model_type,
            'model_version': self.model_version,
            'training_record_id': self.training_record.id if self.training_record else None,
            'saved_at': timezone.now().isoformat(),
        }
        
        model_path = self.model_dir / f'{self.model_type}_v{self.model_version}.pkl'
        
        with open(model_path, 'wb') as f:
            pickle.dump(model_data, f)
        
        # 保存元数据
        metadata = {
            'model_type': self.model_type,
            'model_version': self.model_version,
            'feature_names': self.feature_names,
            'training_record_id': self.training_record.id if self.training_record else None,
            'saved_at': timezone.now().isoformat(),
        }
        
        metadata_path = self.model_dir / f'{self.model_type}_v{self.model_version}_metadata.json'
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, default=str)
    
    def load_model(self, model_path: Optional[str] = None) -> bool:
        """
        加载已保存的模型
        
        Args:
            model_path: 模型文件路径，如果为None则加载最新版本
        
        Returns:
            是否加载成功
        """
        if model_path is None:
            # 查找最新模型
            model_files = list(self.model_dir.glob('*.pkl'))
            if not model_files:
                return False
            # 选择最新的模型文件
            model_path = str(max(model_files, key=os.path.getctime))
        
        try:
            with open(model_path, 'rb') as f:
                model_data = pickle.load(f)
            
            self.model = model_data['model']
            self.scaler = model_data['scaler']
            self.feature_names = model_data['feature_names']
            self.model_type = model_data.get('model_type', self.model_type)
            self.model_version = model_data.get('model_version', self.model_version)
            
            return True
        except Exception as e:
            print(f"Error loading model: {e}")
            return False
    
    def predict(self, features: Dict) -> Tuple[float, Dict]:
        """
        使用模型进行预测
        
        Args:
            features: 特征字典
        
        Returns:
            (预测值, 预测详情)
        """
        if self.model is None:
            # 尝试加载模型
            if not self.load_model():
                # 如果没有模型，使用规则基线预测
                return self._rule_based_prediction(features)
        
        # 准备特征向量
        X = pd.DataFrame([features])
        
        # 确保所有特征都存在
        for feature in self.feature_names:
            if feature not in X.columns:
                X[feature] = 0.0
        
        # 选择并排序特征
        X = X[self.feature_names]
        
        # 填充缺失值
        X = X.fillna(X.mean())
        
        # 标准化
        X_scaled = self.scaler.transform(X)
        
        # 预测
        prediction = self.model.predict(X_scaled)[0]
        
        # 确保预测值在合理范围内
        prediction = max(0.0, min(100.0, float(prediction)))
        
        # 计算特征重要性影响
        feature_importance = {}
        if hasattr(self.model, 'feature_importances_'):
            for i, feature in enumerate(self.feature_names):
                feature_importance[feature] = float(self.model.feature_importances_[i])
        elif hasattr(self.model, 'coef_'):
            for i, feature in enumerate(self.feature_names):
                feature_importance[feature] = float(self.model.coef_[i])
        
        details = {
            'model_type': self.model_type,
            'model_version': self.model_version,
            'feature_importance': feature_importance,
        }
        
        return prediction, details
    
    def _rule_based_prediction(self, features: Dict) -> Tuple[float, Dict]:
        """
        基于规则的基线预测（当没有训练好的模型时使用）
        """
        score = 80.0
        
        # 基于特征的规则评分
        # 温度偏差
        if 'temperature_out_of_range_ratio' in features:
            score -= features['temperature_out_of_range_ratio'] * 30
        
        # 湿度偏差
        if 'humidity_out_of_range_ratio' in features:
            score -= features['humidity_out_of_range_ratio'] * 20
        
        # 土壤湿度偏差
        if 'soil_moisture_out_of_range_ratio' in features:
            score -= features['soil_moisture_out_of_range_ratio'] * 25
        
        # 温度快速变化
        if 'temperature_trend_slope' in features:
            if abs(features['temperature_trend_slope']) > 2:
                score -= min(15, abs(features['temperature_trend_slope']) * 3)
        
        # 土壤湿度持续下降
        if 'soil_moisture_trend_slope' in features:
            if features['soil_moisture_trend_slope'] < -5:
                score -= min(20, abs(features['soil_moisture_trend_slope']) * 2)
        
        # 光照不足
        if 'light_intensity_mean' in features:
            if features['light_intensity_mean'] < 500:
                score -= 10
        
        # 确保分数在范围内
        score = max(0.0, min(100.0, score))
        
        details = {
            'model_type': 'RuleBased',
            'model_version': '1.0.0',
            'note': '使用规则基线预测，建议训练机器学习模型获得更准确的预测',
        }
        
        return score, details


# 全局模型训练器实例
def get_default_trainer() -> ModelTrainer:
    """
    获取默认的模型训练器（已加载模型）
    """
    trainer = ModelTrainer('RandomForest')
    trainer.load_model()  # 尝试加载已保存的模型
    return trainer


# 创建默认训练器
default_trainer = get_default_trainer()
