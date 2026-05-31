from django.db import models
from django.contrib.auth.models import AbstractUser
from .manager import OtpVerificationManager


# Create your models here.

class User(AbstractUser):
    email = models.EmailField(unique=True)
    pending_email = models.EmailField(null=True,blank=True)
    is_verified = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self):
        return self.email
    
    class Meta:
        db_table = "users"
    
class OtpVerification(models.Model):
    class Choice(models.TextChoices):
        SIGNUP = "signup","Sign Up"
        EMAIL_CHANGE = "email_change","Email Change"
    user = models.ForeignKey(User,on_delete=models.CASCADE,related_name="otp_verifications")
    otp_hash = models.CharField(max_length=255)
    purpose = models.CharField(max_length=30,choices=Choice.choices)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = OtpVerificationManager()

    class Meta:
        indexes = [
            models.Index(fields=["user","purpose"])
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user","purpose"],
                name="unique_user_purpose_otp"
            )
        ]
        ordering = ["-created_at"]
        db_table = "otp_verifications"

    def __str__(self):
        return f"{self.user.email} - {self.purpose}"

class Profile(models.Model):
    user = models.OneToOneField(User,on_delete=models.CASCADE,related_name="profile")
    name = models.CharField(max_length=200)
    bio = models.TextField()
    profile_picture = models.ImageField(upload_to="profile/",default="default.png")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
    
    class Meta:
        db_table = "profiles"