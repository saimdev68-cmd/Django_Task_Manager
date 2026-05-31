from django import forms
from .models import User , Profile 
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.forms import PasswordResetForm , SetPasswordForm
from django.template.loader import render_to_string
from .tasks import send_password_reset_email


class SignUpForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["email", "username", "password1", "password2"]

    def clean_username(self):
        username = self.cleaned_data.get("username").strip()
        user = User.objects.filter(username=username).first()
        if user and user.is_active:
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email").lower().strip()
        user = User.objects.filter(email=email).first()
        if user and user.is_active:
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def validate_unique(self):
        pass

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        placeholders = {
            "email": "Enter your email",
            "username": "Choose a username",
            "password1": "Create a password",
            "password2": "Confirm your password",
        }
        for field, placeholder in placeholders.items():
            self.fields[field].widget.attrs["placeholder"] = placeholder
        self.fields["username"].help_text = ""
        self.fields["password1"].help_text = ""
        self.fields["password2"].help_text = ""
    
class LoginForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(
        attrs={
            "placeholder":"Enter the email"
        }
    ))
    password = forms.CharField(widget=forms.PasswordInput(
        attrs={
            "placeholder":"Enter the password"
        }
    ))

class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["username"]

class OtpForm(forms.Form):
    otp = forms.CharField(
        max_length=6,
        min_length=6,
        label="Enter OTP",
        widget=forms.TextInput(attrs={
            "placeholder": "Enter 6-digit OTP",
            "inputmode": "numeric",
            "autocomplete": "one-time-code",
        })
    )

    def clean_otp(self):
        otp = self.cleaned_data.get("otp", "").strip()
        otp = otp.replace(" ", "")
        if not otp.isdigit():
            raise forms.ValidationError("OTP must contain only numbers.")
        if len(otp) != 6:
            raise forms.ValidationError("OTP must be exactly 6 digits.")
        return otp

class EmailForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["email"]

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["name","bio","profile_picture"]

class CustomPasswordResetForm(PasswordResetForm):

    def clean_email(self):
        email = self.cleaned_data["email"]
        self.users_cache = list(User.objects.filter(email__iexact=email, is_active=True))
        if not self.users_cache:
            raise forms.ValidationError("No active user found with this email.")
        return email
    
    def send_mail(self, subject_template_name, email_template_name,
                  context, from_email, to_email,
                  html_email_template_name=None):
        subject = render_to_string(subject_template_name, context).strip()
        message = render_to_string(email_template_name, context)
        try:
            send_password_reset_email.delay(
                subject,
                message,
                from_email,
                [to_email],
            )
        except Exception as e:
            raise forms.ValidationError("Email service is currently unavailable. Try again later.")


class CustomPasswordForm(SetPasswordForm):
    new_password1 = forms.CharField(
        label="New Password",
        widget=forms.PasswordInput(attrs={"class":"form-control","placeholder":"Enter New Password"})
    )
    new_password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={"class":"form-control","placeholder":"Confirm New Password"})
    )