import logging
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def send_notification_email(
    *,
    subject: str,
    message: str,
    recipients: list[str],
) -> tuple[bool, str]:
    """
    Wysyła powiadomienie e-mail przez skonfigurowany serwer SMTP (lub console backend w dev).
    Nigdy nie blokuje głównego obiegu aplikacji w razie tymczasowego błędu SMTP.
    """
    clean_recipients = [r.strip() for r in recipients if r and "@" in r]
    if not clean_recipients:
        return False, "Brak poprawnych adresów odbiorców."

    try:
        send_mail(
            subject=f"[eUprawnienia] {subject}",
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=clean_recipients,
            fail_silently=False,
        )
        return True, f"Wysłano wiadomość do: {', '.join(clean_recipients)}."
    except Exception as exc:
        logger.warning("Błąd wysyłki e-mail SMTP: %s", exc)
        return False, f"Błąd wysyłki SMTP: {exc}"


def get_smtp_status() -> dict:
    return {
        "enabled": bool(settings.SMTP_ENABLED),
        "backend": settings.EMAIL_BACKEND,
        "host": settings.EMAIL_HOST or "(nie skonfigurowano)",
        "port": settings.EMAIL_PORT,
        "use_tls": bool(settings.EMAIL_USE_TLS),
        "use_ssl": bool(settings.EMAIL_USE_SSL),
        "from_email": settings.DEFAULT_FROM_EMAIL,
        "has_credentials": bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD),
    }
