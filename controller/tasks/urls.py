from django.urls import path
from .views import TaskListView, TaskCreateView, TaskDetailView, PendingTasksApiView, ResultApiView

urlpatterns = [
    path('', TaskListView.as_view(), name='task_list'),
    path('tasks/new/', TaskCreateView.as_view(), name='task_create'),
    path('tasks/<int:pk>/', TaskDetailView.as_view(), name='task_detail'),

    # API for Worker
    path('api/tasks/pending/', PendingTasksApiView.as_view(), name='api_pending'),
    path('api/result/', ResultApiView.as_view(), name='api_result'),
]
