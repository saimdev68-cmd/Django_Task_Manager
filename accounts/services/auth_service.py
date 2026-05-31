import logging
from django.db import transaction, IntegrityError, DatabaseError

from .otp_service import OTPService
from accounts.models import User, OtpVerification, Profile

logger = logging.getLogger(__name__)


class AuthStatus:
    CREATED = "created"
    OTP_RESENT = "otp_resent"
    USERNAME_TAKEN = "username_taken"


class AuthServiceError(Exception):
    pass


class SignupConflictError(AuthServiceError):
    pass


class SignupDatabaseError(AuthServiceError):
    pass


class AuthService:

    @staticmethod
    def signup_or_resend_otp(email, username, password, client_ip):
        email = email.lower().strip()
        username = username.strip()

        try:
            with transaction.atomic():
                user = (
                    User.objects.select_for_update()
                    .filter(email=email)
                    .first()
                )

                if user and not user.is_active:
                    if user.username != username:
                        username_taken = (
                            User.objects.select_for_update()
                            .filter(username=username)
                            .exclude(id=user.id)
                            .exists()
                        )

                        if username_taken:
                            return None , AuthStatus.USERNAME_TAKEN

                        if not username_taken:
                            user.username = username
                            user.save(update_fields=["username"])

                    OTPService.generate_otp(
                        user=user,
                        purpose=OtpVerification.Choice.SIGNUP,
                        client_ip=client_ip,
                    )

                    return user, AuthStatus.OTP_RESENT

                if User.objects.filter(username=username).select_for_update().first():
                    return None, AuthStatus.USERNAME_TAKEN

                user = User.objects.create_user(
                    email=email,
                    username=username,
                    password=password,
                    is_active=False,
                )
                Profile.objects.create(user=user)
                OTPService.generate_otp(
                    user=user,
                    purpose=OtpVerification.Choice.SIGNUP,
                    client_ip=client_ip,
                )
                return user, AuthStatus.CREATED

        except IntegrityError as exc:
            logger.warning(
                "signup_integrity_error",
                extra={
                    "email": email,
                    "username": username,
                    "error": str(exc),
                },
            )
            raise SignupConflictError(
                "Account creation conflict occurred."
            ) from exc

        except DatabaseError as exc:
            logger.exception(
                "signup_database_error",
                extra={
                    "email": email,
                    "username": username,
                },
            )
            raise SignupDatabaseError(
                "Database error occurred during signup."
            ) from exc

        except Exception as exc:
            logger.exception(
                "signup_service_error",
                extra={
                    "email": email,
                    "username": username,
                },
            )
            raise AuthServiceError(
                "Unexpected signup error."
            ) from exc