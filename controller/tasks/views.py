import json
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.shortcuts import get_object_or_404, redirect, render

from .models import Task, Result
from .forms import TaskForm


# ─── Web views ────────────────────────────────────────────────────────────────

class TaskListView(View):
    def get(self, request):
        tasks = Task.objects.all()
        return render(request, 'tasks/list.html', {'tasks': tasks})


class TaskCreateView(View):
    def get(self, request):
        form = TaskForm()
        return render(request, 'tasks/create.html', {'form': form})

    def post(self, request):
        form = TaskForm(request.POST)
        if form.is_valid():
            task = form.save()
            return redirect('task_detail', pk=task.pk)
        return render(request, 'tasks/create.html', {'form': form})


class TaskDetailView(View):
    def get(self, request, pk):
        task = get_object_or_404(Task, pk=pk)
        result = getattr(task, 'result', None)
        return render(request, 'tasks/detail.html', {'task': task, 'result': result})


# ─── API for Worker ───────────────────────────────────────────────────────────

@method_decorator(csrf_exempt, name='dispatch')
class PendingTasksApiView(View):
    """GET /api/tasks/pending/ — вернуть первую задачу в статусе pending и перевести в running."""

    def get(self, request):
        task = Task.objects.filter(status=Task.Status.PENDING).first()
        if not task:
            return JsonResponse({'task': None})

        task.status = Task.Status.RUNNING
        task.save(update_fields=['status', 'updated_at'])

        return JsonResponse({
            'task': {
                'id': task.pk,
                'router_ip': task.router_ip,
                'router_login': task.router_login,
                'router_password': task.router_password,
                'router_type': task.router_type,
            }
        })


@method_decorator(csrf_exempt, name='dispatch')
class ResultApiView(View):
    """POST /api/result/ — принять результат от Worker-а."""

    def post(self, request):
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'invalid JSON'}, status=400)

        task_id = data.get('task_id')
        status = data.get('status')

        if not task_id or status not in ('success', 'error'):
            return JsonResponse({'error': 'task_id and status (success|error) required'}, status=400)

        task = get_object_or_404(Task, pk=task_id)

        if status == 'success':
            task.status = Task.Status.SUCCESS
            task.error_message = ''
            task.save(update_fields=['status', 'error_message', 'updated_at'])

            Result.objects.update_or_create(
                task=task,
                defaults={
                    'ssid': data.get('ssid', ''),
                    'wifi_password': data.get('wifi_password', ''),
                    'serial_number': data.get('serial_number', ''),
                    'raw_response': data,
                },
            )
        else:
            task.status = Task.Status.ERROR
            task.error_message = data.get('error_message', 'Unknown error')
            task.save(update_fields=['status', 'error_message', 'updated_at'])

        return JsonResponse({'ok': True})
