from datetime import timedelta
from django.views import View
from django.utils import timezone
from django.urls import reverse_lazy
from django.shortcuts import redirect, get_object_or_404
from django.views.generic import (
    TemplateView, ListView, CreateView, UpdateView, DeleteView
)
from django.db.models.functions import TruncDate
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import Task
from .forms import TaskForm
from .mixins import FilterMixin
from django.db import transaction
from datetime import timedelta
from django.utils import timezone
from django.db.models import (
    Count, Q, Case, When, IntegerField, Sum, Value
)
from django.contrib import messages

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        user = self.request.user

        today = timezone.now().date()
        start_date = today - timedelta(days=6)
        tasks_qs = (
            Task.objects
            .filter(user=user)
            .only("id", "title", "status", "created_at")
            .order_by("-created_at")
        )

        context["tasks"] = tasks_qs[:5] 
        context["task_stats"] = tasks_qs.aggregate(
            total_tasks=Count("id"),
            pending_tasks=Count("id", filter=Q(status=Task.Choice.pending)),
            completed_tasks=Count("id", filter=Q(status=Task.Choice.completed)),
            failed_tasks=Count("id", filter=Q(status=Task.Choice.failed)),
        )
        dates = [start_date + timedelta(days=i) for i in range(7)]
        labels = [d.strftime("%Y-%m-%d") for d in dates]

        chart_qs = (
            Task.objects
            .filter(
                user=user,
                created_at__date__gte=start_date
            )
            .annotate(date=TruncDate("created_at"))
            .values("date")
            .annotate(
                total=Count("id"),

                completed=Sum(
                    Case(
                        When(status=Task.Choice.completed, then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                ),

                failed=Sum(
                    Case(
                        When(status=Task.Choice.failed, then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                ),
            )
            .order_by("date")
        )
        data_map = {item["date"]: item for item in chart_qs}

        def build(key):
            return [data_map.get(d, {}).get(key, 0) for d in dates]
        
        context.update({
            "chart_labels": labels,
            "total_data": build("total"),
            "completed_data": build("completed"),
            "failed_data": build("failed"),
        })

        return context

class TaskListView(LoginRequiredMixin, FilterMixin, ListView):
    template_name = "list.html"
    context_object_name = "tasks"
    paginate_by = 20
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = Task.objects.filter(user=self.request.user).only(
            "id", "title", "status", "created_at", "due_date"
        )
        return self.filter(queryset)


class TaskCreateView(LoginRequiredMixin, CreateView):
    template_name = "create.html"
    form_class = TaskForm
    success_url = reverse_lazy("task:home")

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request,"Task Added Successfully")
        return super().form_valid(form)


class TaskUpdateView(LoginRequiredMixin, UpdateView):
    template_name = "update.html"
    form_class = TaskForm
    success_url = reverse_lazy("task:home")

    def get_queryset(self):
        return Task.objects.filter(user=self.request.user)


class TaskDeleteView(LoginRequiredMixin, DeleteView):
    model = Task
    success_url = reverse_lazy("task:home")

    def get_queryset(self):
        return Task.objects.filter(user=self.request.user)

class TaskToggleStatusView(LoginRequiredMixin, View):
    def post(self, request, pk):
        with transaction.atomic():
            task = get_object_or_404(
                Task.objects.select_for_update(),
                pk=pk,
                user=request.user
            )

            if task.status != Task.Choice.pending:
                return redirect("task:list")

            task.status = Task.Choice.completed
            task.complete_or_failed_at = timezone.now()
            task.save(update_fields=["status", "complete_or_failed_at"])

        return redirect("task:list")
    
class TaskSearchView(LoginRequiredMixin,FilterMixin,ListView):
    template_name = "list.html"
    context_object_name = "tasks"
    paginate_by = 20

    def get_queryset(self):
        queryset = Task.objects.filter(user=self.request.user)
        q = self.request.GET.get("q")
        if q:
            queryset = queryset.filter(title__icontains=q)
        return self.filter(queryset)