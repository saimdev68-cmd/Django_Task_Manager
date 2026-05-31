from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("signup/", views.SignUpView.as_view(), name="signup"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("otp/verify/", views.OtpVerifyView.as_view(), name="otp_verify"),
    path("otp/resend/", views.ResendOtpView.as_view(), name="otp_resend"),
    path("email/edit/", views.EmailEditView.as_view(), name="email_edit"),
    path("email/otp/verify/", views.EmailOtpVerifyView.as_view(), name="email_otp_verify"),
    path("email/otp/resend/", views.EmailResendOtpView.as_view(), name="email_otp_resend"),
    path("password/reset/", views.PasswordresetView.as_view(), name="password_reset"),
    path("password/reset/done/", views.PasswordresetDoneView.as_view(), name="password_reset_done"),
    path("password/reset/<uidb64>/<token>/",views.PasswordresetConfirmView.as_view(),name="password_reset_confirm",),
    path("password/reset/complete/", views.PasswordresetCompleteView.as_view(), name="password_reset_complete"),
    path("password/change/", views.PasswordchangeView.as_view(), name="password_change"),
    path("password/change/done/", views.PasswordchangeDoneView.as_view(), name="password_change_done"),
    path("profile/detail/", views.ProfileDetailView.as_view(), name="profile_detail"),
    path("profile/edit/", views.ProfileEditView.as_view(), name="profile_edit"),
]