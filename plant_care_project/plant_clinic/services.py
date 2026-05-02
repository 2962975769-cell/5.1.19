"""
植物诊所诊断服务
提供AI辅助诊断和专家建议功能
"""
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from django.utils import timezone
from django.db.models import Q, Count

from .models import (
    Diagnosis, Disease, Symptom, TreatmentPlan,
    ExpertProfile, DiagnosisFeedback
)
from plants.models import Plant
from sensors.models import SensorData
from ai_module.models import HealthPrediction, AnomalyDetection


class DiagnosisService:
    """
    诊断服务类
    提供AI诊断、症状匹配、治疗方案生成等功能
    """
    
    # 环境因子权重配置
    ENVIRONMENT_WEIGHTS = {
        'temperature': 0.25,
        'humidity': 0.20,
        'light': 0.15,
        'soil_moisture': 0.25,
        'soil_ph': 0.10,
        'ec_value': 0.05,
    }
    
    # 症状-病害匹配规则
    SYMPTOM_DISEASE_RULES = {
        # 叶片黄化
        '叶片黄化': [
            {'disease': '缺铁症', 'probability': 0.3, 'conditions': {'soil_ph': '>7.0'}},
            {'disease': '缺氮症', 'probability': 0.25, 'conditions': {'soil_moisture': '正常'}},
            {'disease': '根腐病', 'probability': 0.2, 'conditions': {'soil_moisture': '过高'}},
            {'disease': '温度胁迫', 'probability': 0.15, 'conditions': {'temperature': '异常'}},
        ],
        # 叶片斑点
        '叶片斑点': [
            {'disease': '叶斑病', 'probability': 0.4, 'conditions': {'humidity': '过高'}},
            {'disease': '炭疽病', 'probability': 0.3, 'conditions': {'temperature': '高温', 'humidity': '高'}},
            {'disease': '细菌性斑点病', 'probability': 0.2, 'conditions': {'humidity': '过高'}},
        ],
        # 叶片卷曲
        '叶片卷曲': [
            {'disease': '蚜虫危害', 'probability': 0.4, 'conditions': {}},
            {'disease': '病毒病', 'probability': 0.3, 'conditions': {}},
            {'disease': '温度胁迫', 'probability': 0.2, 'conditions': {'temperature': '异常'}},
        ],
        # 叶片枯萎
        '叶片枯萎': [
            {'disease': '根腐病', 'probability': 0.4, 'conditions': {'soil_moisture': '过高'}},
            {'disease': '枯萎病', 'probability': 0.3, 'conditions': {}},
            {'disease': '干旱胁迫', 'probability': 0.25, 'conditions': {'soil_moisture': '过低'}},
        ],
        # 生长缓慢
        '生长缓慢': [
            {'disease': '缺氮症', 'probability': 0.3, 'conditions': {}},
            {'disease': '缺磷症', 'probability': 0.25, 'conditions': {}},
            {'disease': '光照不足', 'probability': 0.2, 'conditions': {'light': '过低'}},
            {'disease': '温度不适', 'probability': 0.15, 'conditions': {'temperature': '异常'}},
        ],
        # 落花落果
        '落花落果': [
            {'disease': '温度胁迫', 'probability': 0.35, 'conditions': {'temperature': '异常'}},
            {'disease': '水分胁迫', 'probability': 0.25, 'conditions': {'soil_moisture': '波动'}},
            {'disease': '光照不足', 'probability': 0.2, 'conditions': {'light': '过低'}},
            {'disease': '营养缺乏', 'probability': 0.15, 'conditions': {}},
        ],
    }
    
    def __init__(self):
        # 加载病害知识库
        self.disease_knowledge = self._load_disease_knowledge()
    
    def _load_disease_knowledge(self) -> Dict:
        """
        加载病害知识库
        """
        # 从数据库加载病害信息
        diseases = Disease.objects.all()
        
        knowledge = {}
        for disease in diseases:
            knowledge[disease.name] = {
                'id': disease.id,
                'type': disease.disease_type,
                'severity': disease.default_severity,
                'description': disease.description,
                'symptoms': disease.symptoms_description,
                'environmental_triggers': disease.environmental_triggers,
                'ideal_conditions': disease.ideal_conditions,
                'treatment_methods': disease.treatment_methods,
                'prevention_methods': disease.prevention_methods,
            }
        
        return knowledge
    
    def diagnose_from_symptoms(
        self,
        plant: Plant,
        symptoms: List[str],
        environment_data: Optional[Dict] = None,
        images: Optional[List] = None
    ) -> Diagnosis:
        """
        基于症状进行诊断
        
        Args:
            plant: 植物对象
            symptoms: 症状列表
            environment_data: 环境数据
            images: 图片列表
        
        Returns:
            Diagnosis对象
        """
        # 1. 分析症状，计算可能的病害
        disease_probabilities = self._calculate_disease_probabilities(
            symptoms, 
            environment_data or {}
        )
        
        # 2. 获取最可能的病害
        sorted_diseases = sorted(
            disease_probabilities.items(),
            key=lambda x: x[1]['probability'],
            reverse=True
        )
        
        # 3. 生成诊断结果
        primary_disease = None
        ai_possible_diseases = []
        diagnosis_text = ""
        recommendations = []
        
        if sorted_diseases:
            # 获取主要病害
            top_disease_name, top_disease_info = sorted_diseases[0]
            
            try:
                primary_disease = Disease.objects.get(name=top_disease_name)
            except Disease.DoesNotExist:
                pass
            
            # 构建可能病害列表
            for disease_name, disease_info in sorted_diseases[:5]:
                ai_possible_diseases.append({
                    'name': disease_name,
                    'probability': disease_info['probability'],
                    'severity': disease_info.get('severity', 'moderate'),
                    'reasoning': disease_info.get('reasoning', ''),
                })
            
            # 生成诊断文本
            diagnosis_text = self._generate_diagnosis_text(
                plant, 
                symptoms, 
                sorted_diseases,
                environment_data
            )
            
            # 生成建议
            recommendations = self._generate_recommendations(
                sorted_diseases,
                environment_data or {},
                plant
            )
        
        # 4. 确定严重程度
        severity = self._determine_severity(sorted_diseases, environment_data)
        
        # 5. 创建诊断记录
        diagnosis = Diagnosis.objects.create(
            plant=plant,
            user=plant.user,
            diagnosis_type='ai',
            status='pending',
            primary_disease=primary_disease,
            symptoms_description=', '.join(symptoms),
            environment_data=environment_data or {},
            images=images or [],
            ai_confidence=sorted_diseases[0][1]['probability'] if sorted_diseases else 0.0,
            ai_possible_diseases=ai_possible_diseases,
            diagnosis=diagnosis_text,
            recommendations=recommendations,
            severity=severity,
        )
        
        # 添加症状关联
        for symptom_name in symptoms:
            try:
                symptom = Symptom.objects.get(name__icontains=symptom_name)
                diagnosis.symptoms.add(symptom)
            except:
                pass
        
        return diagnosis
    
    def _calculate_disease_probabilities(
        self,
        symptoms: List[str],
        environment_data: Dict
    ) -> Dict[str, Dict]:
        """
        计算病害概率
        """
        disease_scores = {}
        
        # 1. 基于症状匹配
        for symptom in symptoms:
            # 查找匹配的症状规则
            for rule_symptom, diseases in self.SYMPTOM_DISEASE_RULES.items():
                if symptom in rule_symptom or rule_symptom in symptom:
                    for disease_info in diseases:
                        disease_name = disease_info['disease']
                        base_probability = disease_info['probability']
                        
                        # 检查环境条件是否匹配
                        condition_match = self._check_environment_conditions(
                            disease_info.get('conditions', {}),
                            environment_data
                        )
                        
                        # 调整概率
                        if condition_match:
                            adjusted_probability = base_probability * 1.5
                        else:
                            adjusted_probability = base_probability * 0.5
                        
                        # 累加分数
                        if disease_name not in disease_scores:
                            disease_scores[disease_name] = {
                                'probability': 0.0,
                                'symptom_matches': [],
                                'severity': 'moderate',
                                'reasoning': [],
                            }
                        
                        disease_scores[disease_name]['probability'] += adjusted_probability
                        disease_scores[disease_name]['symptom_matches'].append(symptom)
                        disease_scores[disease_name]['reasoning'].append(
                            f"症状 '{symptom}' 匹配病害特征"
                        )
        
        # 2. 基于环境数据
        env_disease_scores = self._analyze_environment_for_diseases(environment_data)
        
        for disease_name, score_info in env_disease_scores.items():
            if disease_name not in disease_scores:
                disease_scores[disease_name] = {
                    'probability': 0.0,
                    'symptom_matches': [],
                    'severity': 'moderate',
                    'reasoning': [],
                }
            
            disease_scores[disease_name]['probability'] += score_info['probability']
            disease_scores[disease_name]['reasoning'].extend(score_info['reasoning'])
        
        # 3. 归一化概率
        if disease_scores:
            total_prob = sum(info['probability'] for info in disease_scores.values())
            if total_prob > 0:
                for disease_name in disease_scores:
                    disease_scores[disease_name]['probability'] /= total_prob
        
        return disease_scores
    
    def _check_environment_conditions(
        self,
        conditions: Dict,
        environment_data: Dict
    ) -> bool:
        """
        检查环境条件是否匹配
        """
        if not conditions:
            return True
        
        for factor, expected in conditions.items():
            actual_value = environment_data.get(factor)
            
            if actual_value is None:
                continue
            
            # 简单的条件匹配
            if expected == '过高' and actual_value > 0.7:
                return True
            elif expected == '过低' and actual_value < 0.3:
                return True
            elif expected == '异常' and (actual_value < 0.3 or actual_value > 0.7):
                return True
            elif expected == '正常' and 0.3 <= actual_value <= 0.7:
                return True
        
        return False
    
    def _analyze_environment_for_diseases(
        self,
        environment_data: Dict
    ) -> Dict[str, Dict]:
        """
        分析环境数据，找出可能的病害
        """
        disease_scores = {}
        
        # 温度分析
        temp_status = environment_data.get('temperature_status', 'normal')
        temp_value = environment_data.get('temperature', 0.5)
        
        if temp_status == 'too_high' or temp_value > 0.8:
            # 高温相关病害
            disease_info = {
                'probability': 0.15,
                'reasoning': [
                    f'高温环境（评分: {temp_value:.2f}）可能诱发：炭疽病、白粉病、细菌性病害'
                ],
            }
            disease_scores['高温胁迫'] = disease_info
        
        elif temp_status == 'too_low' or temp_value < 0.3:
            # 低温相关病害
            disease_info = {
                'probability': 0.15,
                'reasoning': [
                    f'低温环境（评分: {temp_value:.2f}）可能诱发：冷害、冻害、灰霉病'
                ],
            }
            disease_scores['低温胁迫'] = disease_info
        
        # 湿度分析
        humidity_status = environment_data.get('humidity_status', 'normal')
        humidity_value = environment_data.get('humidity', 0.5)
        
        if humidity_status == 'too_high' or humidity_value > 0.8:
            # 高湿相关病害
            disease_info = {
                'probability': 0.2,
                'reasoning': [
                    f'高湿环境（评分: {humidity_value:.2f}）可能诱发：叶斑病、炭疽病、霜霉病、根腐病'
                ],
            }
            disease_scores['高湿诱发病害'] = disease_info
        
        # 土壤湿度分析
        sm_status = environment_data.get('soil_moisture_status', 'normal')
        sm_value = environment_data.get('soil_moisture', 0.5)
        
        if sm_status == 'too_high' or sm_value > 0.8:
            # 过湿相关病害
            disease_info = {
                'probability': 0.25,
                'reasoning': [
                    f'土壤过湿（评分: {sm_value:.2f}）可能诱发：根腐病、枯萎病、茎腐病'
                ],
            }
            disease_scores['根腐病风险'] = disease_info
        
        elif sm_status == 'too_low' or sm_value < 0.2:
            # 干旱相关
            disease_info = {
                'probability': 0.15,
                'reasoning': [
                    f'土壤干旱（评分: {sm_value:.2f}）可能诱发：生理性干旱、红蜘蛛危害'
                ],
            }
            disease_scores['干旱胁迫'] = disease_info
        
        return disease_scores
    
    def _generate_diagnosis_text(
        self,
        plant: Plant,
        symptoms: List[str],
        sorted_diseases: List[Tuple],
        environment_data: Dict
    ) -> str:
        """
        生成诊断文本
        """
        if not sorted_diseases:
            return f"根据提供的症状和环境数据，无法确定具体病害。建议提供更多症状描述或图片。"
        
        top_disease, top_info = sorted_diseases[0]
        
        text = f"## AI诊断结果\n\n"
        text += f"**植物**: {plant.name}\n"
        text += f"**表现症状**: {', '.join(symptoms)}\n\n"
        
        text += f"### 主要诊断\n"
        text += f"**最可能病害**: {top_disease}\n"
        text += f"**置信度**: {top_info['probability']*100:.1f}%\n"
        text += f"**严重程度**: {self._get_severity_text(top_info.get('severity', 'moderate'))}\n\n"
        
        if top_info.get('reasoning'):
            text += f"**诊断依据**:\n"
            for reason in top_info['reasoning'][:3]:
                text += f"- {reason}\n"
            text += "\n"
        
        # 其他可能病害
        if len(sorted_diseases) > 1:
            text += f"### 其他可能病害\n"
            for disease, info in sorted_diseases[1:4]:
                text += f"- **{disease}**: {info['probability']*100:.1f}%\n"
            text += "\n"
        
        # 环境分析
        text += f"### 环境因素分析\n"
        if environment_data:
            for key, value in environment_data.items():
                if isinstance(value, (int, float)):
                    text += f"- {self._get_factor_name(key)}: {value*100:.0f}分\n"
        else:
            text += "- 未提供环境数据\n"
        
        return text
    
    def _generate_recommendations(
        self,
        sorted_diseases: List[Tuple],
        environment_data: Dict,
        plant: Plant
    ) -> List[Dict]:
        """
        生成建议措施
        """
        recommendations = []
        
        # 1. 针对主要病害的建议
        if sorted_diseases:
            top_disease, top_info = sorted_diseases[0]
            
            # 通用建议
            recommendations.append({
                'priority': 'high',
                'category': '紧急处理',
                'title': f'针对{top_disease}的处理建议',
                'description': self._get_disease_treatment(top_disease),
                'actions': self._get_treatment_actions(top_disease),
            })
        
        # 2. 环境调整建议
        env_recommendations = self._generate_environment_recommendations(environment_data)
        recommendations.extend(env_recommendations)
        
        # 3. 预防建议
        recommendations.append({
            'priority': 'medium',
            'category': '预防措施',
            'title': '加强观察与监测',
            'description': '密切观察植物状况，记录症状变化。',
            'actions': [
                '每天检查植物状态',
                '记录症状发展情况',
                '监测环境参数变化',
                '定期拍照对比',
            ],
        })
        
        recommendations.append({
            'priority': 'medium',
            'category': '预防措施',
            'title': '改善养护习惯',
            'description': '调整养护方法，创造更适宜的生长环境。',
            'actions': [
                '检查浇水频率和量',
                '确保光照充足',
                '保持良好通风',
                '定期清洁叶片',
            ],
        })
        
        # 4. 寻求帮助建议
        recommendations.append({
            'priority': 'low',
            'category': '进一步帮助',
            'title': '如症状持续或加重',
            'description': '建议咨询专家或到社区寻求帮助。',
            'actions': [
                '发布到社区获取更多建议',
                '咨询植物专家',
                '采集样本进行专业检测',
            ],
        })
        
        return recommendations
    
    def _get_disease_treatment(self, disease_name: str) -> str:
        """
        获取病害治疗方法
        """
        # 从数据库查找
        try:
            disease = Disease.objects.get(name__icontains=disease_name)
            if disease.treatment_methods:
                return '; '.join(disease.treatment_methods[:3])
        except:
            pass
        
        # 默认治疗方法
        treatments = {
            '根腐病': '立即停止浇水，检查根系情况，切除腐烂部分，换土重栽。使用杀菌剂处理。',
            '叶斑病': '摘除病叶，改善通风，降低湿度，使用杀菌剂喷洒。',
            '炭疽病': '清除病株，改善通风，使用杀菌剂，避免高湿环境。',
            '白粉病': '改善通风，降低湿度，使用杀菌剂，避免过度施肥。',
            '蚜虫危害': '使用肥皂水喷洒，或使用杀虫剂，引入天敌如瓢虫。',
            '红蜘蛛危害': '增加湿度，使用杀虫剂，定期喷水清洗叶片。',
            '缺氮症': '施用氮肥，如尿素、腐熟的有机肥。',
            '缺铁症': '施用螯合铁肥，调整土壤pH值。',
            '干旱胁迫': '及时浇水，检查土壤保水性，增加覆盖物。',
            '高温胁迫': '遮阳降温，增加通风，喷水增湿。',
            '低温胁迫': '移至温暖处，避免冷风，减少浇水。',
        }
        
        for key, value in treatments.items():
            if key in disease_name:
                return value
        
        return '建议隔离病株，改善环境条件，咨询专业人士获取针对性治疗方案。'
    
    def _get_treatment_actions(self, disease_name: str) -> List[str]:
        """
        获取具体的治疗行动
        """
        actions = {
            '根腐病': [
                '立即停止浇水',
                '小心取出植物，检查根系',
                '用消毒剪刀切除腐烂部分',
                '用多菌灵等杀菌剂浸泡根系',
                '更换新的无菌土壤',
                '重新种植，控制浇水量',
            ],
            '叶斑病': [
                '及时摘除病叶，集中销毁',
                '改善通风条件，降低湿度',
                '使用代森锰锌、百菌清等杀菌剂',
                '避免叶片积水',
                '加强光照',
            ],
            '蚜虫危害': [
                '用高压水枪冲洗叶片',
                '用肥皂水（1:500）喷洒',
                '使用吡虫啉等杀虫剂',
                '悬挂黄板诱杀',
                '引入瓢虫等天敌',
            ],
            '缺氮症': [
                '施用尿素（每盆5-10粒）',
                '或施用腐熟的饼肥水',
                '或使用叶面肥喷施',
                '每2周一次，连续2-3次',
            ],
        }
        
        for key, value in actions.items():
            if key in disease_name:
                return value
        
        return [
            '隔离患病植物，防止传播',
            '改善环境条件（通风、光照、湿度）',
            '观察症状发展，记录变化',
            '如症状加重，咨询专业人士',
        ]
    
    def _generate_environment_recommendations(
        self,
        environment_data: Dict
    ) -> List[Dict]:
        """
        生成环境调整建议
        """
        recommendations = []
        
        # 温度
        temp_value = environment_data.get('temperature', 0.5)
        temp_status = environment_data.get('temperature_status', 'normal')
        
        if temp_status == 'too_high' or temp_value > 0.8:
            recommendations.append({
                'priority': 'high',
                'category': '环境调整',
                'title': '降低环境温度',
                'description': '当前温度偏高，可能导致植物胁迫。',
                'actions': [
                    '移至阴凉处或使用遮阳网',
                    '增加通风',
                    '避免阳光直射',
                    '地面喷水降温',
                ],
            })
        elif temp_status == 'too_low' or temp_value < 0.3:
            recommendations.append({
                'priority': 'high',
                'category': '环境调整',
                'title': '提高环境温度',
                'description': '当前温度偏低，可能导致冷害。',
                'actions': [
                    '移至温暖室内',
                    '使用加热设备（注意安全）',
                    '避免冷风直吹',
                    '减少浇水量',
                ],
            })
        
        # 湿度
        humidity_value = environment_data.get('humidity', 0.5)
        humidity_status = environment_data.get('humidity_status', 'normal')
        
        if humidity_status == 'too_high' or humidity_value > 0.8:
            recommendations.append({
                'priority': 'medium',
                'category': '环境调整',
                'title': '降低环境湿度',
                'description': '当前湿度过高，易诱发病害。',
                'actions': [
                    '加强通风',
                    '减少浇水频率',
                    '避免叶面喷水',
                    '使用除湿设备',
                ],
            })
        
        # 土壤湿度
        sm_value = environment_data.get('soil_moisture', 0.5)
        sm_status = environment_data.get('soil_moisture_status', 'normal')
        
        if sm_status == 'too_high' or sm_value > 0.8:
            recommendations.append({
                'priority': 'high',
                'category': '浇水调整',
                'title': '控制浇水',
                'description': '土壤湿度过高，可能导致根系问题。',
                'actions': [
                    '立即停止浇水',
                    '检查排水孔是否堵塞',
                    '松土增加透气性',
                    '移至通风处加速干燥',
                ],
            })
        elif sm_status == 'too_low' or sm_value < 0.2:
            recommendations.append({
                'priority': 'high',
                'category': '浇水调整',
                'title': '及时浇水',
                'description': '土壤过于干燥，植物可能缺水。',
                'actions': [
                    '浇透水，直到排水孔流出水',
                    '检查盆土保水性',
                    '增加覆盖物减少蒸发',
                    '调整浇水频率',
                ],
            })
        
        return recommendations
    
    def _determine_severity(
        self,
        sorted_diseases: List[Tuple],
        environment_data: Dict
    ) -> str:
        """
        确定严重程度
        """
        if not sorted_diseases:
            return 'mild'
        
        top_probability = sorted_diseases[0][1]['probability']
        
        # 基于概率
        if top_probability > 0.6:
            base_severity = 'severe'
        elif top_probability > 0.4:
            base_severity = 'moderate'
        else:
            base_severity = 'mild'
        
        # 基于环境风险
        env_risk = 0
        for key, value in environment_data.items():
            if isinstance(value, (int, float)):
                if value < 0.2 or value > 0.8:
                    env_risk += 1
        
        if env_risk >= 2 and base_severity != 'severe':
            # 升级严重程度
            if base_severity == 'mild':
                return 'moderate'
            elif base_severity == 'moderate':
                return 'severe'
        
        return base_severity
    
    def _get_severity_text(self, severity: str) -> str:
        """
        获取严重程度文本
        """
        severity_map = {
            'mild': '轻度',
            'moderate': '中度',
            'severe': '严重',
            'critical': '危重',
        }
        return severity_map.get(severity, '中度')
    
    def _get_factor_name(self, factor: str) -> str:
        """
        获取环境因子名称
        """
        factor_map = {
            'temperature': '温度评分',
            'humidity': '湿度评分',
            'light': '光照评分',
            'soil_moisture': '土壤湿度评分',
            'soil_ph': '土壤PH评分',
            'ec_value': '电导率评分',
        }
        return factor_map.get(factor, factor)
    
    def diagnose_from_alert(self, alert) -> Optional[Diagnosis]:
        """
        从社区警报生成诊断
        
        Args:
            alert: Alert对象
        
        Returns:
            Diagnosis对象或None
        """
        plant = alert.plant
        
        # 准备环境数据
        environment_data = {}
        
        if alert.sensor_data:
            sd = alert.sensor_data
            environment_data = {
                'temperature': sd.temperature,
                'humidity': sd.humidity,
                'light_intensity': sd.light_intensity,
                'soil_moisture': sd.soil_moisture,
                'temperature_status': sd.temperature_status,
                'humidity_status': sd.humidity_status,
                'light_status': sd.light_status,
                'soil_moisture_status': sd.soil_moisture_status,
            }
        
        # 根据警报类型推断症状
        symptoms = []
        
        alert_symptom_map = {
            'temperature': ['温度异常相关症状', '叶片可能发黄或萎蔫'],
            'humidity': ['湿度异常相关症状'],
            'light': ['光照异常相关症状', '生长可能受影响'],
            'soil_moisture': ['土壤湿度异常', '根系可能受影响'],
        }
        
        for key, syms in alert_symptom_map.items():
            if key in alert.alert_type:
                symptoms.extend(syms)
        
        if not symptoms:
            symptoms = [alert.description[:50]]
        
        # 生成诊断
        try:
            diagnosis = self.diagnose_from_symptoms(
                plant=plant,
                symptoms=symptoms,
                environment_data=environment_data,
                images=alert.images,
            )
            
            # 关联警报
            diagnosis.alert = alert
            diagnosis.save()
            
            return diagnosis
        except Exception as e:
            print(f"诊断生成失败: {e}")
            return None
    
    def generate_treatment_plan(
        self,
        diagnosis: Diagnosis,
        user_input: Optional[Dict] = None
    ) -> TreatmentPlan:
        """
        生成治疗方案
        
        Args:
            diagnosis: 诊断对象
            user_input: 用户输入
        
        Returns:
            TreatmentPlan对象
        """
        plant = diagnosis.plant
        
        # 生成治疗步骤
        treatment_steps = []
        
        # 基于诊断建议生成步骤
        for i, rec in enumerate(diagnosis.recommendations):
            step = {
                'id': i + 1,
                'title': rec.get('title', f'步骤 {i+1}'),
                'description': rec.get('description', ''),
                'actions': rec.get('actions', []),
                'priority': rec.get('priority', 'medium'),
                'category': rec.get('category', '治疗'),
                'duration_days': 7,  # 默认7天
                'status': 'pending',
            }
            treatment_steps.append(step)
        
        # 生成检查点
        checkpoints = [
            {
                'day': 3,
                'title': '第一次检查',
                'description': '观察症状是否有改善',
                'check_items': ['症状变化', '新叶生长', '整体状态'],
            },
            {
                'day': 7,
                'title': '第二次检查',
                'description': '评估治疗效果',
                'check_items': ['症状是否减轻', '是否有新症状', '环境参数'],
            },
            {
                'day': 14,
                'title': '最终评估',
                'description': '判断是否需要继续治疗',
                'check_items': ['恢复情况', '是否完全康复', '是否需要调整方案'],
            },
        ]
        
        # 创建治疗方案
        treatment_plan = TreatmentPlan.objects.create(
            diagnosis=diagnosis,
            plant=plant,
            user=plant.user,
            title=f"{plant.name} - {diagnosis.severity}治疗方案",
            description=f"针对诊断结果的个性化治疗方案。主要问题: {diagnosis.diagnosis[:100]}...",
            status='planned',
            start_date=timezone.now().date(),
            estimated_end_date=timezone.now().date() + timedelta(days=14),
            treatment_steps=treatment_steps,
            required_materials=self._get_required_materials(diagnosis),
            expected_outcome=self._generate_expected_outcome(diagnosis),
            checkpoints=checkpoints,
        )
        
        return treatment_plan
    
    def _get_required_materials(self, diagnosis: Diagnosis) -> List[Dict]:
        """
        获取所需材料
        """
        materials = []
        
        # 通用材料
        materials.append({
            'name': '消毒工具',
            'description': '剪刀、镊子等需要消毒',
            'optional': False,
        })
        
        materials.append({
            'name': '杀菌剂',
            'description': '如多菌灵、百菌清等',
            'optional': True,
        })
        
        materials.append({
            'name': '新土壤',
            'description': '如果需要换盆',
            'optional': True,
        })
        
        # 根据严重程度添加
        if diagnosis.severity in ['severe', 'critical']:
            materials.append({
                'name': '杀虫剂/杀菌剂',
                'description': '根据具体病害选择',
                'optional': False,
            })
        
        return materials
    
    def _generate_expected_outcome(self, diagnosis: Diagnosis) -> str:
        """
        生成预期效果
        """
        if diagnosis.severity == 'mild':
            return "预计7-10天内症状明显改善，2周内基本恢复正常。"
        elif diagnosis.severity == 'moderate':
            return "预计2周内症状得到控制，3-4周内逐渐恢复。期间需要持续观察。"
        elif diagnosis.severity == 'severe':
            return "治疗周期预计4-6周，需要严格按照方案执行。如症状持续加重，建议咨询专业人士。"
        else:
            return "情况较为严重，建议立即采取措施并咨询专家。"


# 全局诊断服务实例
diagnosis_service = DiagnosisService()
