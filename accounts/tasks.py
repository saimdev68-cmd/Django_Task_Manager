import logging
from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from smtplib import SMTPException 

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(SMTPException, ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    retry_kwargs={"max_retries": 5},
    acks_late=True,
    reject_on_worker_lost=True
)
def send_email_task(self, subject, message, email):

    try:
        validate_email(email)
        sent = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False
        )
        if sent != 1:
            raise SMTPException("Email not sent properly")
        logger.info("EMAIL_SENT",extra={"email": email, "task_id": self.request.id})
        return {"status": "success", "email": email}
    except ValidationError:
        logger.error("INVALID_EMAIL",extra={"email": email})
        return {"status": "failed", "reason": "invalid_email"}
    except Exception as exc:
        logger.exception("EMAIL_TASK_FAILED",extra={"email": email,"error":str(exc)})
        raise

@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_password_reset_email(self, subject, message, from_email, recipient_list):
    try:
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=recipient_list,
        )
        logger.info("PASSWORD_RESET_EMAIL_SENT",extra={"recipient_list": recipient_list,"sent_count": sent_count,"task_id": self.request.id,})

        return {"status": "success","task_id": self.request.id,"recipients": recipient_list,"sent_count": sent_count,}

    except Exception as exc:
        logger.error("PASSWORD_RESET_EMAIL_FAILED",
            extra={
                "recipient_list": recipient_list,
                "task_id": self.request.id,
                "error": str(exc),
            },
            exc_info=True,
        )
        raise self.retry(exc=exc)