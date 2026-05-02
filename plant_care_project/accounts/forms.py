from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm, AuthenticationForm
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

User = get_user_model()


class UserRegistrationForm(UserCreationForm):
    """
    用户注册表单
    """
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control'}),
        label='邮箱地址'
    )
    phone = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        label='手机号',
        max_length=20
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'phone', 'password1', 'password2']
        labels = {
            'username': '用户名',
            'password1': '密码',
            'password2': '确认密码',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ['username', 'password1', 'password2']:
            self.fields[field_name].widget.attrs.update({'class': 'form-control'})

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('该邮箱已被注册。')
        return email


class UserLoginForm(AuthenticationForm):
    """
    用户登录表单
    """
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '请输入用户名或邮箱'
        }),
        label='用户名/邮箱'
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': '请输入密码'
        }),
        label='密码'
    )

    class Meta:
        model = User
        fields = ['username', 'password']


class UserProfileForm(UserChangeForm):
    """
    用户资料编辑表单
    """
    password = None  # 移除密码字段

    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'email', 'phone',
            'avatar', 'bio', 'gender', 'birth_date', 'location', 'plant_experience'
        ]
        labels = {
            'first_name': '名',
            'last_name': '姓',
            'email': '邮箱',
            'phone': '手机号',
            'avatar': '头像',
            'bio': '个人简介',
            'gender': '性别',
            'birth_date': '出生日期',
            'location': '所在地区',
            'plant_experience': '植物养护经验',
        }
        widgets = {
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'birth_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'plant_experience': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ['first_name', 'last_name', 'email', 'phone', 'location']:
            self.fields[field_name].widget.attrs.update({'class': 'form-control'})


class PasswordResetRequestForm(forms.Form):
    """
    密码重置请求表单
    """
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': '请输入注册邮箱'}),
        label='邮箱地址'
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if not User.objects.filter(email=email).exists():
            raise forms.ValidationError('该邮箱未注册。')
        return email


class PasswordResetForm(forms.Form):
    """
    密码重置表单
    """
    new_password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '请输入新密码'}),
        label='新密码'
    )
    new_password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '请再次输入新密码'}),
        label='确认新密码'
    )

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get('new_password1')
        password2 = cleaned_data.get('new_password2')

        if password1 and password2 and password1 != password2:
            raise forms.ValidationError('两次输入的密码不一致。')

        if password1 and len(password1) < 8:
            raise forms.ValidationError('密码长度至少为8位。')

        return cleaned_data
