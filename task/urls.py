from django.urls import path
from . import views

app_name = "task"

urlpatterns = [
    path("", views.DashboardView.as_view(), name="home"),
    path("tasks/", views.TaskListView.as_view(), name="list"),
    path("tasks/create/", views.TaskCreateView.as_view(), name="create"),
    path("tasks/<int:pk>/edit/", views.TaskUpdateView.as_view(), name="update"),
    path("tasks/<int:pk>/delete/", views.TaskDeleteView.as_view(), name="delete"),
    path("tasks/<int:pk>/toggle-status/", views.TaskToggleStatusView.as_view(), name="status"),
    path("search",views.TaskSearchView.as_view(),name="search")
]