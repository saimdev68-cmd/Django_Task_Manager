from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Profile, OtpVerification

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "email",
        "id",
        "username",
        "is_verified",
        "is_active",
        "is_staff",
    )

    fieldsets = (
        ("Authentication", {
            "fields": (
                "email",
                "password",
            )
        }),

        ("Personal Info", {
            "fields": (
                "username",
                "pending_email",
            )
        }),

        ("Verification", {
            "fields": (
                "is_verified",
            )
        }),

        ("Permissions", {
            "fields": (
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),

        ("Important Dates", {
            "fields": (
                "date_joined",
                "last_login",
                "updated_at",
            )
        }),
    )
    readonly_fields = ["date_joined","last_login","updated_at"]

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "name",
        "created_at",
    )

    fields = (
        "user",
        "name",
        "bio",
        "profile_picture",
        "created_at",
        "updated_at",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

@admin.register(OtpVerification)
class OtpVerificationAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "purpose",
        "expires_at",
        "created_at",
    )