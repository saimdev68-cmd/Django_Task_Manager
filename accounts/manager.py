from django.utils import timezone
from django.db import models

class OtpVerificationManager(models.Manager):

    def expired(self):
        return self.filter(expires_at__lt=timezone.now())
    
    def active(self):
        return self.filter(expires_at__gt=timezone.now())
    