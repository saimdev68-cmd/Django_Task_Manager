import secrets
import hashlib
import logging
from datetime import timedelta

from django.utils import timezone
from django.db import transaction

from accounts.models import OtpVerification
from accounts.tasks import send_email_task
from .cache_service import OTPRateLimiter
from .email_service import OTPEmailTemplates

logger = logging.getLogger(__name__)


class OTPService:

    OTP_EXPIRY_MINUTES = 5

    @staticmethod
    def hash_otp(otp):
        return hashlib.sha256(otp.encode()).hexdigest()

    @classmethod
    def generate_otp(cls, user, purpose, client_ip, email=None):

        if OTPRateLimiter.is_blocked(client_ip, purpose):
            raise Exception(
                f"Blocked. Try again in {OTPRateLimiter.format_duration(OTPRateLimiter.get_block_remaining(client_ip, purpose))}"
            )

        if not OTPRateLimiter.can_send_email(client_ip, purpose):
            raise Exception("Too many OTP requests. Try again later.")

        otp_code = f"{secrets.randbelow(900000) + 100000:06d}"

        with transaction.atomic():
            obj, _ = OtpVerification.objects.update_or_create(
                user=user,
                purpose=purpose,
                defaults={
                    "otp_hash": cls.hash_otp(otp_code),
                    "expires_at": timezone.now()
                    + timedelta(minutes=cls.OTP_EXPIRY_MINUTES),
                },
            )

            OTPRateLimiter.set_resend_cooldown(client_ip, purpose)
            
            if purpose == OtpVerification.Choice.SIGNUP:
                transaction.on_commit(
                    lambda: send_email_task.delay(
                        subject=OTPEmailTemplates.signup_subject(),
                        message=OTPEmailTemplates.signup_message(otp_code),
                        email=email or user.email,
                    )
                )
            elif purpose == OtpVerification.Choice.EMAIL_CHANGE:
                transaction.on_commit(
                    lambda: send_email_task.delay(
                        subject=OTPEmailTemplates.email_change_subject(),
                        message=OTPEmailTemplates.email_change_message(otp_code),
                        email=user.pending_email,
                    )
                )
            else:
                transaction.on_commit(
                    lambda: send_email_task.delay(
                        subject=OTPEmailTemplates.default_subject(),
                        message=OTPEmailTemplates.default_message(otp_code),
                        email=user.pending,
                    )
                )

        return obj

    @classmethod
    def verify_otp(cls, user, purpose, otp_code: str, client_ip: str):

        if OTPRateLimiter.is_blocked(client_ip, purpose):
            return {
                "success": False,
                "message": f"Blocked for {OTPRateLimiter.format_duration(OTPRateLimiter.get_block_remaining(client_ip, purpose))}",
                "attempts_left": OTPRateLimiter.remaining_attempts(client_ip, purpose),
            }

        record = OtpVerification.objects.filter(user=user, purpose=purpose).first()

        if not record:
            return {"success": False, "message": "OTP not found."}

        if record.expires_at < timezone.now():
            record.delete()
            return {"success": False, "message": "OTP expired."}

        if cls.hash_otp(otp_code) == record.otp_hash:
            OTPRateLimiter.reset(client_ip, purpose)
            record.delete()
            return {"success": True, "message": "OTP verified successfully."}

        OTPRateLimiter.record_failed_attempt(client_ip, purpose)
        attempts_left = OTPRateLimiter.remaining_attempts(client_ip, purpose)

        if attempts_left == 0:
            return {
                "success": False,
                "message": f"Too many attempts. Blocked for {OTPRateLimiter.format_duration(OTPRateLimiter.get_block_remaining(client_ip, purpose))}",
                "attempts_left": 0,
            }

        return {
            "success": False,
            "message": f"Invalid OTP. {attempts_left} attempt(s) remaining.",
            "attempts_left": attempts_left,
        }

    @classmethod
    def resend_otp(cls, user, purpose, client_ip: str):

        if OTPRateLimiter.is_blocked(client_ip, purpose):
            return {
                "success": False,
                "message": f"Blocked. Try again in {OTPRateLimiter.format_duration(OTPRateLimiter.get_block_remaining(client_ip, purpose))}",
            }

        remaining = OTPRateLimiter.get_resend_remaining(client_ip, purpose)

        if remaining > 0:
            return {
                "success": False,
                "message": f"Please wait {OTPRateLimiter.format_duration(remaining)} before resending.",
                "retry_after": remaining,
            }

        try:
            cls.generate_otp(user=user, purpose=purpose, client_ip=client_ip)
        except Exception as exc:
            return {"success": False, "message": str(exc)}

        return {
            "success": True,
            "message": "OTP sent successfully.",
            "remaining_quota": OTPRateLimiter.remaining_email_quota(client_ip, purpose),
        }