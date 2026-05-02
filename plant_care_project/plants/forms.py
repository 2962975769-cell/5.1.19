from django import forms
from django.utils.translation import gettext_lazy as _
from .models import Plant, CareLog, GrowthRecord, PlantSpecies


class PlantForm(forms.ModelForm):
    """
    植物档案表单
    """
    class Meta:
        model = Plant
        fields = [
            'species', 'name', 'nickname', 'description', 'image',
            'acquisition_date', 'location', 'pot_size', 'soil_type',
            'notes'
        ]
        labels = {
            'species': '植物品种',
            'name': '植物名称',
            'nickname': '昵称',
            'description': '描述',
            'image': '植物图片',
            'acquisition_date': '获取日期',
            'location': '摆放位置',
            'pot_size': '花盆尺寸',
            'soil_type': '土壤类型',
            'notes': '备注',
        }
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'acquisition_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ['name', 'nickname', 'location', 'pot_size', 'soil_type']:
            self.fields[field_name].widget.attrs.update({'class': 'form-control'})
        self.fields['species'].widget.attrs.update({'class': 'form-control'})
        self.fields['image'].widget.attrs.update({'class': 'form-control-file'})


class PlantSpeciesForm(forms.ModelForm):
    """
    植物品种表单
    """
    class Meta:
        model = PlantSpecies
        fields = [
            'name', 'scientific_name', 'category', 'description', 'image',
            'ideal_temperature_min', 'ideal_temperature_max',
            'ideal_humidity_min', 'ideal_humidity_max',
            'ideal_light_min', 'ideal_light_max',
            'ideal_soil_moisture_min', 'ideal_soil_moisture_max',
            'water_frequency', 'sunlight_requirement', 'fertilizer_schedule',
            'common_problems'
        ]
        labels = {
            'name': '品种名称',
            'scientific_name': '学名',
            'category': '植物类别',
            'description': '品种描述',
            'image': '品种图片',
            'ideal_temperature_min': '理想最低温度(°C)',
            'ideal_temperature_max': '理想最高温度(°C)',
            'ideal_humidity_min': '理想最低湿度(%)',
            'ideal_humidity_max': '理想最高湿度(%)',
            'ideal_light_min': '理想最低光照(lux)',
            'ideal_light_max': '理想最高光照(lux)',
            'ideal_soil_moisture_min': '理想最低土壤湿度(%)',
            'ideal_soil_moisture_max': '理想最高土壤湿度(%)',
            'water_frequency': '浇水频率',
            'sunlight_requirement': '光照需求',
            'fertilizer_schedule': '施肥周期',
            'common_problems': '常见问题',
        }
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'common_problems': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'category': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in [
            'name', 'scientific_name', 'water_frequency',
            'sunlight_requirement', 'fertilizer_schedule'
        ]:
            self.fields[field_name].widget.attrs.update({'class': 'form-control'})
        for field_name in [
            'ideal_temperature_min', 'ideal_temperature_max',
            'ideal_humidity_min', 'ideal_humidity_max',
            'ideal_light_min', 'ideal_light_max',
            'ideal_soil_moisture_min', 'ideal_soil_moisture_max'
        ]:
            self.fields[field_name].widget.attrs.update({'class': 'form-control', 'type': 'number', 'step': '0.1'})
        self.fields['image'].widget.attrs.update({'class': 'form-control-file'})


class CareLogForm(forms.ModelForm):
    """
    养护日志表单
    """
    class Meta:
        model = CareLog
        fields = ['care_type', 'description', 'quantity', 'unit', 'image', 'notes']
        labels = {
            'care_type': '养护类型',
            'description': '详细描述',
            'quantity': '用量',
            'unit': '单位',
            'image': '养护图片',
            'notes': '备注',
        }
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'care_type': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ['quantity', 'unit']:
            self.fields[field_name].widget.attrs.update({'class': 'form-control'})
        self.fields['image'].widget.attrs.update({'class': 'form-control-file'})


class GrowthRecordForm(forms.ModelForm):
    """
    生长记录表单
    """
    class Meta:
        model = GrowthRecord
        fields = [
            'record_date', 'height', 'width', 'leaf_count', 'stem_diameter',
            'has_new_growth', 'is_flowering', 'image', 'notes'
        ]
        labels = {
            'record_date': '记录日期',
            'height': '高度(cm)',
            'width': '宽度(cm)',
            'leaf_count': '叶片数量',
            'stem_diameter': '茎干直径(cm)',
            'has_new_growth': '是否有新生长',
            'is_flowering': '是否开花',
            'image': '生长图片',
            'notes': '备注',
        }
        widgets = {
            'record_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'has_new_growth': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_flowering': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ['height', 'width', 'leaf_count', 'stem_diameter']:
            self.fields[field_name].widget.attrs.update({'class': 'form-control', 'type': 'number', 'step': '0.1'})
        self.fields['image'].widget.attrs.update({'class': 'form-control-file'})
