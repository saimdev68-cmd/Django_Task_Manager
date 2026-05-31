import time
from django.core.cache import cache
from django.core.exceptions import ValidationError

PASSWORD_RESET_LIMIT_SECONDS = 300

class OTPRateLimiter:

    EMAIL_LIMIT_PER_WINDOW = 3
    EMAIL_WINDOW_SECONDS = 600

    RESEND_COOLDOWN_SECONDS = 60

    MAX_FAILED_ATTEMPTS = 3
    BLOCK_DURATION_SECONDS = 180

  
    @staticmethod
    def _email_key(ip_address, purpose):
        return f"otp:email:{ip_address}:{purpose}"

    @staticmethod
    def _resend_key(ip_address, purpose):
        return f"otp:resend:{ip_address}:{purpose}"

    @staticmethod
    def _attempt_key(ip_address, purpose):
        return f"otp:attempts:{ip_address}:{purpose}"

    @staticmethod
    def _block_key(ip_address, purpose):
        return f"otp:block:{ip_address}:{purpose}"

    @staticmethod
    def format_duration(seconds):
        minutes = seconds // 60
        remaining_seconds = seconds % 60
        return f"{minutes}m {remaining_seconds}s" if minutes else f"{remaining_seconds}s"

    @classmethod
    def is_blocked(cls, ip_address, purpose):
        return cache.get(cls._block_key(ip_address, purpose)) is not None

    @classmethod
    def get_block_remaining(cls, ip_address, purpose):
        timestamp = cache.get(cls._block_key(ip_address, purpose))
        if not timestamp:
            return 0
        return max(0, int(cls.BLOCK_DURATION_SECONDS - (time.time() - timestamp)))

    @classmethod
    def block(cls, ip_address, purpose):
        cache.set(
            cls._block_key(ip_address, purpose),
            time.time(),
            timeout=cls.BLOCK_DURATION_SECONDS,
        )

    @classmethod
    def set_resend_cooldown(cls, ip_address, purpose):
        cache.set(
            cls._resend_key(ip_address, purpose),
            time.time(),
            timeout=cls.RESEND_COOLDOWN_SECONDS,
        )

    @classmethod
    def get_resend_remaining(cls, ip_address, purpose):
        timestamp = cache.get(cls._resend_key(ip_address, purpose))
        if not timestamp:
            return 0
        return max(0, int(cls.RESEND_COOLDOWN_SECONDS - (time.time() - timestamp)))

    @classmethod
    def can_send_email(cls, ip_address, purpose):
        now = time.time()
        key = cls._email_key(ip_address, purpose)
        timestamps = cache.get(key) or []
        timestamps = [t for t in timestamps if now - t < cls.EMAIL_WINDOW_SECONDS]
        if len(timestamps) >= cls.EMAIL_LIMIT_PER_WINDOW:
            cache.set(key, timestamps, timeout=cls.EMAIL_WINDOW_SECONDS)
            return False
        timestamps.append(now)
        cache.set(key, timestamps, timeout=cls.EMAIL_WINDOW_SECONDS)
        return True

    @classmethod
    def remaining_email_quota(cls, ip_address, purpose):
        now = time.time()
        key = cls._email_key(ip_address, purpose)
        timestamps = cache.get(key) or []
        timestamps = [t for t in timestamps if now - t < cls.EMAIL_WINDOW_SECONDS]
        return max(0, cls.EMAIL_LIMIT_PER_WINDOW - len(timestamps))

    @classmethod
    def record_failed_attempt(cls, ip_address, purpose):
        key = cls._attempt_key(ip_address, purpose)
        now = time.time()
        attempts = cache.get(key) or []
        attempts.append(now)
        cache.set(key, attempts, timeout=cls.BLOCK_DURATION_SECONDS)
        if len(attempts) >= cls.MAX_FAILED_ATTEMPTS:
            cls.block(ip_address, purpose)

        return len(attempts)

    @classmethod
    def remaining_attempts(cls, ip_address, purpose):
        key = cls._attempt_key(ip_address, purpose)
        attempts = cache.get(key) or []
        return max(0, cls.MAX_FAILED_ATTEMPTS - len(attempts))

    @classmethod
    def reset(cls, ip_address, purpose):
        cache.delete(cls._email_key(ip_address, purpose))
        cache.delete(cls._resend_key(ip_address, purpose))
        cache.delete(cls._attempt_key(ip_address, purpose))
        cache.delete(cls._block_key(ip_address, purpose))

 
def check_password_reset_rate_limit(email: str, ip: str):
    key = f"pwd_reset:{email}:{ip}"

    if cache.get(key):
        raise ValidationError(
            "You can request a password reset only once every 5 minutes from this device."
        )
    
    cache.set(key, True, timeout=PASSWORD_RESET_LIMIT_SECONDS)