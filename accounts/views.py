import logging
import hashlib
from .forms import SignUpForm , OtpForm , LoginForm , EmailForm , UserForm , ProfileForm , CustomPasswordResetForm , CustomPasswordForm
from .models import User , Profile , OtpVerification
from .utils import get_client_ip
from .services.otp_service import OTPService
from .services.auth_service import AuthService , AuthStatus
from .services.cache_service import check_password_reset_rate_limit
from functools import partial
from django.urls import reverse_lazy
from django.shortcuts import redirect , get_object_or_404 , render
from django.db import transaction
from django.contrib import messages
from django.views import View
from django.contrib.auth import login , logout , authenticate , update_session_auth_hash
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.views.generic import CreateView , FormView , DetailView 
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import PasswordResetView , PasswordResetDoneView , PasswordResetConfirmView , PasswordResetCompleteView , PasswordChangeView , PasswordChangeDoneView

OTP_SESSION_EXPIRY = 600
LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 900

logger = logging.getLogger(__name__)

class SignUpView(CreateView):
    template_name = "signup.html"
    form_class = SignUpForm

    def form_valid(self, form):

        try:
            user, status = AuthService.signup_or_resend_otp(
                email=form.cleaned_data["email"],
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password1"],
                client_ip=get_client_ip(self.request)
            )
            if status == AuthStatus.USERNAME_TAKEN:
                form.add_error("username", "This username is already taken.")
                return self.form_invalid(form)
            self.request.session["user_id"] = user.id
            self.request.session["otp_purpose"] = "signup"
            messages.success(self.request,
                (
                    f"A verification code has been sent to {user.email}."
                    if status == "otp_resent"
                    else f"We’ve sent a verification code to {user.email}."
                )
            )
            return redirect("accounts:otp_verify")
        
        except Exception as exc:
            logger.exception("SIGNUP_FAILED", extra={"error": str(exc)})
            form.add_error(None,"We couldn't complete your signup. Please try again.")
            return self.form_invalid(form)
    
class OtpVerifyView(FormView):
    template_name = "otp_verify.html"
    form_class = OtpForm

    def dispatch(self, request, *args, **kwargs):
        user_id = request.session.get("user_id")
        if not user_id:
            return redirect("accounts:signup")
        request.session.set_expiry(OTP_SESSION_EXPIRY)  
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        otp = form.cleaned_data.get("otp")
        user_id = self.request.session.get("user_id")
        if not user_id:
            return redirect("accounts:signup")
        user = get_object_or_404(User, id=user_id)
        if user.is_active and getattr(user, "is_verified", False):
            self.request.session.pop("user_id", None)
            return redirect("accounts:login")
        purpose = self.request.session.get("otp_purpose", "signup")
        result = OTPService.verify_otp(
            user=user,
            purpose=purpose,
            otp_code=otp,
            client_ip=get_client_ip(self.request)
        )
        if result["success"]:
            user.is_active = True
            user.is_verified = True
            user.save(update_fields=["is_active","is_verified"])
            self.request.session.pop("user_id", None)
            self.request.session.pop("otp_purpose", None)
            login(self.request, user)
            self.request.session.cycle_key()
            messages.success(self.request,"Your account has been successfully verified. You can now continue.")
            return redirect("task:home")
        form.add_error(None, result["message"])
        return self.form_invalid(form)
    
class ResendOtpView(View):
    def post(self,request):
        if not request.session.get("user_id"):
            return redirect ("accounts:signup")
        user = get_object_or_404(User,id=request.session.get("user_id"))
        result = OTPService.resend_otp(user=user,purpose=OtpVerification.Choice.SIGNUP,client_ip=get_client_ip(request))
        if result["success"]:
            messages.success(request,result["message"])
        else:
            messages.error(request,result["message"])
        return redirect ("accounts:otp_verify")
    
class LoginView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect("task:home")
        return render(request, "login.html", {"form": LoginForm()})

    def post(self, request):
        ip = get_client_ip(request)
        email_raw = request.POST.get("email", "").lower().strip()
        cache_key = f"login:{ip}:{email_raw}:{request.path}"
        attempts = cache.get(cache_key, 0)
        if attempts >= LOGIN_MAX_ATTEMPTS:
            messages.error(request, f"Too many attempts. Try again in {LOGIN_LOCKOUT_SECONDS // 60} minutes.")
            return redirect("accounts:login")
        form = LoginForm(request.POST)
        if not form.is_valid():
            return render(request, "login.html", {"form": form})
        email = form.cleaned_data["email"].lower().strip()
        password = form.cleaned_data["password"]
        user = authenticate(request, email=email, password=password)
        if user is None:
            cache.set(cache_key, attempts + 1, timeout=LOGIN_LOCKOUT_SECONDS) 
            logger.warning("LOGIN_FAILED",extra={"email_hash": hashlib.sha256(email.encode()).hexdigest()})
            messages.error(request, "Invalid login credentials.")
            return redirect("accounts:login")
        if not user.is_active or not user.is_verified:
            logger.warning("LOGIN_BLOCKED", extra={"user_id": user.id})
            messages.error(request, "Unable to log in.")
            return redirect("accounts:login")
        cache.delete(cache_key)
        login(request, user)
        request.session.cycle_key()
        logger.info("LOGIN_SUCCESS", extra={"user_id": user.id})
        return redirect("task:home")

class LogoutView(LoginRequiredMixin,View):
    def post(self,request):
        user_id = request.user.id
        logout(request)
        logger.info("USER_LOGOUT",extra={"user_id":user_id})
        return redirect ("accounts:login")

class EmailEditView(LoginRequiredMixin,View):
    def get(self,request):
        form = EmailForm(instance=request.user)
        return render (request,"email_edit.html",{"form":form})
    def post(self,request):
        user = request.user
        form = EmailForm(request.POST, instance=user)
        current_email = user.email
        if not form.is_valid():
            return render (request,"email_edit.html",{"form":form})
        pending_email = form.cleaned_data.get("email")
        if pending_email == current_email:
            messages.info(request, "Email is already up to date.")
            return redirect("accounts:profile_detail")
        try:
            with transaction.atomic():
                user.email = current_email
                user.pending_email = pending_email
                user.save(update_fields=["email", "pending_email"])
                request.session["email_change"] = True
                transaction.on_commit(
                    partial(
                        OTPService.generate_otp,
                        user=user,
                        purpose=OtpVerification.Choice.EMAIL_CHANGE,
                        email=pending_email,
                        client_ip=get_client_ip(request)   
                    ))
                logger.info("EMAIL_CHANGE_INITIATED",extra={"user_id":user.id,"new_email":pending_email})
                messages.success(request,"Verification OTP sent to your new email.")
                return redirect("accounts:email_otp_verify")
        except Exception as exc:
            logger.exception("EMAIL_CHANGE_FAILED",extra={"user_id":user.id,"error":str(exc)})
            form.add_error(None, "Something went wrong. Please try again.")
            return render(request, "email_edit.html", {"form": form})
    
class EmailOtpVerifyView(LoginRequiredMixin,FormView):
    template_name = "email_otp_verify.html"
    form_class = OtpForm

    def dispatch(self, request, *args, **kwargs):
        if not request.session.get("email_change"):
            return redirect ("accounts:profile_detail")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        otp = form.cleaned_data.get("otp")
        user = self.request.user
        result = OTPService.verify_otp(
            user=user,
            purpose=OtpVerification.Choice.EMAIL_CHANGE,
            otp_code=otp,
            client_ip=get_client_ip(self.request)
        )
        if result["success"]:
            user.email = user.pending_email
            user.pending_email = None
            user.save(update_fields=["email","pending_email"])
            self.request.session.pop("email_change", None)
            messages.success(self.request,"OTP Verified")
            return redirect ("accounts:profile_detail")
        messages.error(self.request,result["message"])
        return self.form_invalid(form)
        
    
class EmailResendOtpView(LoginRequiredMixin,View):
    def post(self,request):
        user = request.user
        result = OTPService.resend_otp(user=user,purpose=OtpVerification.Choice.EMAIL_CHANGE,client_ip=get_client_ip(request))
        if result["success"]:
            messages.success(request,result["message"])
        else:
            messages.error(request,result["message"])
        return redirect ("accounts:email_otp_verify")
    
class PasswordresetView(PasswordResetView):
    form_class = CustomPasswordResetForm
    template_name = "password_reset.html"
    subject_template_name = "subject.txt"
    email_template_name = "email.txt"
    success_url = reverse_lazy("accounts:password_reset_done")

    def form_valid(self, form):
        try:
            email = form.cleaned_data["email"]
            ip = get_client_ip(self.request)
            check_password_reset_rate_limit(email, ip)
            response = super().form_valid(form)
            self.request.session["password_reset_email_sent"] = True
            self.request.session.modified = True
            return response

        except ValidationError as e:
            form.add_error("email", e.message)
            return self.form_invalid(form)
        
    def dispatch(self, request, *args, **kwargs):
        request.session.pop("password_reset_email_sent", None)
        return super().dispatch(request, *args, **kwargs)
    
class PasswordresetDoneView(PasswordResetDoneView):
    template_name = "password_reset_done.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.session.get("password_reset_email_sent"):
            return redirect("accounts:login")
        request.session.pop("password_reset_email_sent", None)
        request.session.modified = True
        return super().dispatch(request, *args, **kwargs)

class PasswordresetConfirmView(PasswordResetConfirmView):
    template_name = "password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")
    form_class = CustomPasswordForm

    def form_valid(self, form):
        user = form.user
        response = super().form_valid(form)
        self.request.session.pop("password_reset_email_sent", None)
        self.request.session["password_reset_complete"] = True
        self.request.session.modified = True
        logger.info("PASSWORD_RESET_SUCCESS",extra={"user_id": user.id})
        return response

class PasswordresetCompleteView(PasswordResetCompleteView):
    template_name = "password_reset_complete.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.session.get("password_reset_complete"):
            return redirect("accounts:login")
        request.session.pop("password_reset_complete", None)
        return super().dispatch(request, *args, **kwargs)

class PasswordchangeView(LoginRequiredMixin,PasswordChangeView):
    template_name = "password_change.html"
    form_class = CustomPasswordForm
    success_url = reverse_lazy("accounts:password_change_done")

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.session["password_change"] = True
        logger.info("PASSWORD_CHANGED",extra={"user_id": self.request.user.id})
        messages.success(self.request, "Password updated successfully.")
        return response

class PasswordchangeDoneView(LoginRequiredMixin,PasswordChangeDoneView):
    template_name = "password_change_done.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.session.get("password_change"):
            return redirect ("accounts:password_change")
        request.session.pop("password_change",None)
        return super().dispatch(request, *args, **kwargs)

class ProfileDetailView(LoginRequiredMixin,DetailView):
    template_name = "profile_detail.html"
    context_object_name = "profile"

    def get_object(self, queryset = None):
        return get_object_or_404(Profile.objects.select_related("user"),user=self.request.user)

    
class ProfileEditView(LoginRequiredMixin, View):

    def get(self, request):
        return render(request, "profile_edit.html", {
            "user_form": UserForm(instance=request.user),
            "profile_form": ProfileForm(instance=request.user.profile),
        })

    def post(self, request):
        user_form = UserForm(request.POST, instance=request.user)
        profile_form = ProfileForm(request.POST,request.FILES,instance=request.user.profile)
        if not (user_form.is_valid() and profile_form.is_valid()):
            return render(request, "profile_edit.html", {
                "user_form": user_form,
                "profile_form": profile_form,
            })
        try:
            with transaction.atomic():
                user = user_form.save()
                profile = profile_form.save()
                logger.info("PROFILE_UPDATED",extra={"user_id": user.id, "profile_id": profile.id})
                messages.success(request, "Profile updated successfully.")
                return redirect("accounts:profile_detail")
        except Exception as exc:
            logger.exception("PROFILE_UPDATE_FAILED",extra={"user_id": request.user.id, "error": str(exc)})
            messages.error(request, "Something went wrong. Try again.")
            return render(request, "profile_edit.html", {
                "user_form": user_form,
                "profile_form": profile_form,
            })