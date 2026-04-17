from django import forms
from .models import Task


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['router_ip', 'router_login', 'router_password', 'router_type']
        widgets = {
            'router_password': forms.PasswordInput(render_value=True),
        }
        labels = {
            'router_ip': 'IP адрес или хост',
            'router_login': 'Логин',
            'router_password': 'Пароль',
            'router_type': 'Тип устройства / Маршрут парсинга',
        }
