from django.db import models


class Task(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Ожидает'
        RUNNING = 'running', 'Выполняется'
        SUCCESS = 'success', 'Успешно'
        ERROR = 'error', 'Ошибка'

    router_ip = models.CharField(max_length=256, verbose_name='IP роутера')
    router_login = models.CharField(max_length=128, verbose_name='Логин')
    router_password = models.CharField(max_length=128, verbose_name='Пароль')
    router_type = models.CharField(
        max_length=32,
        choices=[
            ('auto', 'Автоопределение'),
            ('tplink', 'TP-Link'),
            ('huawei', 'Huawei'),
            ('keenetic', 'Keenetic'),
            ('mikrotik', 'MikroTik'),
            ('dlink', 'D-Link'),
        ],
        default='auto',
        verbose_name='Тип роутера'
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name='Статус',
    )
    error_message = models.TextField(blank=True, verbose_name='Сообщение об ошибке')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлена')

    class Meta:
        verbose_name = 'Задача'
        verbose_name_plural = 'Задачи'
        ordering = ['-created_at']

    def __str__(self):
        return f'Задача #{self.pk} — {self.router_ip} [{self.get_status_display()}]'

    @property
    def duration(self):
        if self.status in (self.Status.SUCCESS, self.Status.ERROR):
            delta = self.updated_at - self.created_at
            return int(delta.total_seconds())
        return None


class Result(models.Model):
    task = models.OneToOneField(Task, on_delete=models.CASCADE, related_name='result')
    ssid = models.CharField(max_length=256, blank=True, verbose_name='SSID')
    wifi_password = models.CharField(max_length=256, blank=True, verbose_name='Пароль Wi-Fi')
    serial_number = models.CharField(max_length=256, blank=True, verbose_name='Серийный номер')
    raw_response = models.JSONField(default=dict, verbose_name='Сырой ответ')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Результат'
        verbose_name_plural = 'Результаты'

    def __str__(self):
        return f'Результат задачи #{self.task_id}'
