
class OTPEmailTemplates:

    @staticmethod
    def signup_subject():
        return "Verify your account"

    @staticmethod
    def signup_message(otp):
        return f"""
Welcome 👋

Your verification code is:

{otp}

This code expires in 5 minutes.

If you didn’t create this account, you can safely ignore this email.
"""

    @staticmethod
    def email_change_subject():
        return "Confirm your email change"

    @staticmethod
    def email_change_message(otp):
        return f"""
Security alert 🔐

We received a request to change your email address.

Your verification code is:

{otp}

If this wasn’t you, please secure your account immediately.
"""

    @staticmethod
    def default_subject():
        return "Your verification code"

    @staticmethod
    def default_message(otp):
        return f"Your OTP is: {otp}"
