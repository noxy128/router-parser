from django.contrib import admin
from .models import Task, Result


class ResultInline(admin.StackedInline):
    model = Result
    extra = 0
    readonly_fields = ('ssid', 'wifi_password', 'serial_number', 'raw_response', 'created_at')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('id', 'router_ip', 'router_login', 'status', 'created_at', 'updated_at')
    list_filter = ('status',)
    readonly_fields = ('status', 'error_message', 'created_at', 'updated_at')
    inlines = [ResultInline]


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ('task', 'ssid', 'serial_number', 'created_at')
    readonly_fields = ('task', 'ssid', 'wifi_password', 'serial_number', 'raw_response', 'created_at')
