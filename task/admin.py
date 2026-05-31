from django.contrib import admin
from .models import Task

# Register your models here.

@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    search_fields = ["title","user__email"]
    list_display = ["title","user__email","status","created_at"]
    list_filter = ["status"]