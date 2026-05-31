from django.db import models
from accounts.models import User

# Create your models here.

class Task(models.Model):
    class Choice(models.TextChoices):
        pending = "pending","Pending"
        completed = "completed","Completed"
        failed = "failed","Failed"
    user = models.ForeignKey(User,on_delete=models.CASCADE,related_name="tasks")
    title = models.CharField(max_length=255)
    status = models.CharField(max_length=25,choices=Choice,default=Choice.pending)
    complete_or_failed_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    due_date = models.DateField()

    def __str__(self):
        return f"{self.title} - {self.user.email}"
    
    class Meta:
        ordering = ["-created_at"]