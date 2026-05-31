from django import forms
from .models import Task
from django.utils import timezone

class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title","due_date"]
        widgets = {
            "due_date":forms.DateInput(
                attrs={
                    "class":"form-control",
                    "type":"date",
                    # "min":timezone.now().date().isoformat()
                }
            )
        }