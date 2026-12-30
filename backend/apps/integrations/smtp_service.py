import logging
from datetime import timedelta
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from apps.core.models import AppSetting, Notification

logger = logging.getLogger(__name__)

SEVERITY_STYLES = {
    "info": {
        "badge_label": "Informacja",
        "badge_bg": "#eff6ff",
        "badge_fg": "#1e40af",
        "badge_border": "#bfdbfe",
    },
    "success": {
        "badge_label": "Zakończono",
        "badge_bg": "#ecfdf5",
        "badge_fg": "#065f46",
        "badge_border": "#a7f3d0",
    },
    "warning": {
        "badge_label": "Wymaga uwagi",
        "badge_bg": "#fffbeb",
        "badge_fg": "#92400e",
        "badge_border": "#fde68a",
    },
    "danger": {
        "badge_label": "Pilne / Alert",
        "badge_bg": "#fef2f2",
        "badge_fg": "#991b1b",
        "badge_border": "#fecaca",
    },
}


def get_int_setting(key: str, default: int) -> int:
    setting = AppSetting.objects.filter(key=key).first()
    if setting and isinstance(setting.value, dict) and "days" in setting.value:
        try:
            return max(1, int(setting.value["days"]))
        except (TypeError, ValueError):
            pass
    return default


def is_email_notifications_enabled() -> bool:
    setting = AppSetting.objects.filter(key="email_notifications_enabled").first()
    if setting and isinstance(setting.value, dict) and "enabled" in setting.value:
        return bool(setting.value["enabled"])
    return True


def build_app_url(target_url: str = "") -> str:
    base = (getattr(settings, "APP_BASE_URL", "") or "").rstrip("/")
    if not target_url:
        return base
    if target_url.startswith("http://") or target_url.startswith("https://"):
        return target_url
    path = target_url if target_url.startswith("/") else f"/{target_url}"
    return f"{base}{path}" if base else path


def _build_plain_text(
    *,
    headline: str,
    intro: str = "",
    details: list[tuple[str, str]] | None = None,
    note_title: str = "",
    note_text: str = "",
    cta_label: str = "",
    cta_url: str = "",
    sections: list[dict] | None = None,
) -> str:
    lines = [
        "KP PSP Oświęcim – eUprawnienia",
        "====================================",
        "",
        headline,
        "",
    ]
    if intro:
        lines.append(intro)
        lines.append("")
    if details:
        for label, value in details:
            lines.append(f"- {label}: {value}")
        lines.append("")
    if sections:
        for sec in sections:
            lines.append(f"## {sec['title']} ({len(sec['rows'])})")
            if sec.get("description"):
                lines.append(sec["description"])
            for row in sec["rows"]:
                lines.append("  * " + " | ".join(str(c) for c in row))
            if sec.get("truncated_note"):
                lines.append(f"  {sec['truncated_note']}")
            lines.append("")
    if note_text:
        if note_title:
            lines.append(f"{note_title}:")
        lines.append(note_text)
        lines.append("")
    if cta_url:
        prefix = f"{cta_label}: " if cta_label else "Link: "
        lines.append(f"{prefix}{cta_url}")
        lines.append("")
    lines.append("--")
    lines.append("Wiadomość wygenerowana automatycznie przez system eUprawnienia.")
    lines.append("Nie zawiera haseł ani pełnych dokumentów. Zaloguj się do aplikacji w sieci służbowej.")
    return "\n".join(lines)


def send_templated_email(
    *,
    subject: str,
    headline: str,
    intro: str = "",
    details: list[tuple[str, str]] | None = None,
    note_title: str = "",
    note_text: str = "",
    recipients: list[str],
    cta_label: str = "",
    cta_url: str = "",
    severity: str = "info",
    badge_label: str | None = None,
    template_name: str = "emails/notification_email.html",
    extra_context: dict | None = None,
    force: bool = False,
) -> tuple[bool, str]:
    """
    Wysyła wiadomość e-mail z wersją tekstową oraz graficzną HTML (KP PSP Oświęcim).
    Nigdy nie blokuje głównego obiegu aplikacji w razie błędu SMTP.
    """
    if not force and not is_email_notifications_enabled():
        return False, "Powiadomienia e-mail są wyłączone w ustawieniach aplikacji."

    seen = set()
    clean_recipients: list[str] = []
    for r in recipients:
        addr = (r or "").strip()
        if addr and "@" in addr and addr.lower() not in seen:
            seen.add(addr.lower())
            clean_recipients.append(addr)

    if not clean_recipients:
        return False, "Brak poprawnych adresów odbiorców."

    style = SEVERITY_STYLES.get(severity, SEVERITY_STYLES["info"])
    full_subject = f"[eUprawnienia] {subject}"
    resolved_url = build_app_url(cta_url) if cta_url else ""
    clean_details = [(str(k), str(v)) for k, v in (details or []) if v not in (None, "")]

    context = {
        "subject": full_subject,
        "headline": headline,
        "intro": intro,
        "details": clean_details,
        "note_title": note_title,
        "note_text": note_text,
        "cta_label": cta_label,
        "cta_url": resolved_url,
        "badge_label": badge_label if badge_label is not None else style["badge_label"],
        "badge_bg": style["badge_bg"],
        "badge_fg": style["badge_fg"],
        "badge_border": style["badge_border"],
    }
    if extra_context:
        context.update(extra_context)

    try:
        html_body = render_to_string(template_name, context)
        text_body = _build_plain_text(
            headline=headline,
            intro=intro,
            details=clean_details,
            note_title=note_title,
            note_text=note_text,
            cta_label=cta_label,
            cta_url=resolved_url,
            sections=context.get("sections"),
        )
        msg = EmailMultiAlternatives(
            subject=full_subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=clean_recipients,
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send(fail_silently=False)
        return True, f"Wysłano wiadomość do: {', '.join(clean_recipients)}."
    except Exception as exc:
        logger.warning("Błąd wysyłki e-mail SMTP: %s", exc)
        return False, f"Błąd wysyłki SMTP: {exc}"


def send_notification_email(
    *,
    subject: str,
    message: str,
    recipients: list[str],
    details: list[tuple[str, str]] | None = None,
    cta_label: str = "",
    cta_url: str = "",
    severity: str = "info",
    force: bool = False,
) -> tuple[bool, str]:
    """
    Kompatybilny wstecznie wrapper wysyłający wiadomość w szacie graficznej KP PSP Oświęcim.
    """
    return send_templated_email(
        subject=subject,
        headline=subject,
        intro=message,
        details=details,
        recipients=recipients,
        cta_label=cta_label,
        cta_url=cta_url,
        severity=severity,
        force=force,
    )


def notify_user(
    *,
    recipient,
    event_type: str,
    title: str,
    message: str,
    target_url: str = "",
    headline: str | None = None,
    details: list[tuple[str, str]] | None = None,
    note_title: str = "",
    note_text: str = "",
    cta_label: str = "Otwórz w eUprawnienia",
    severity: str = "info",
    badge_label: str | None = None,
    send_email: bool = True,
) -> Notification | None:
    """
    Tworzy powiadomienie w aplikacji oraz (jeśli odbiorca ma e-mail) wysyła
    wiadomość HTML z pełnym kontekstem zdarzenia (co, komu, po co, na co, termin).
    """
    if recipient is None:
        return None

    notif = Notification.objects.create(
        recipient=recipient,
        event_type=event_type,
        title=title,
        message=message,
        target_url=target_url,
    )
    if send_email and getattr(recipient, "email", ""):
        send_templated_email(
            subject=title,
            headline=headline or title,
            intro=message,
            details=details,
            note_title=note_title,
            note_text=note_text,
            recipients=[recipient.email],
            cta_label=cta_label,
            cta_url=target_url,
            severity=severity,
            badge_label=badge_label,
        )
    return notif


def get_smtp_status() -> dict:
    return {
        "enabled": bool(settings.SMTP_ENABLED),
        "notifications_enabled": is_email_notifications_enabled(),
        "backend": settings.EMAIL_BACKEND,
        "host": settings.EMAIL_HOST or "(nie skonfigurowano)",
        "port": settings.EMAIL_PORT,
        "use_tls": bool(settings.EMAIL_USE_TLS),
        "use_ssl": bool(settings.EMAIL_USE_SSL),
        "from_email": settings.DEFAULT_FROM_EMAIL,
        "has_credentials": bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD),
        "expiring_warning_days": get_int_setting("expiring_warning_days", 30),
        "review_reminder_days_before": get_int_setting("review_reminder_days_before", 14),
        "app_base_url": getattr(settings, "APP_BASE_URL", ""),
    }


def _collect_user_bucket(buckets: dict, user) -> dict | None:
    if not user or not getattr(user, "is_active", False) or not getattr(user, "email", ""):
        return None
    key = str(user.id)
    if key not in buckets:
        buckets[key] = {
            "user": user,
            "expiring": {},
            "expired": {},
            "reviews": {},
            "inactive": {},
        }
    return buckets[key]


def send_deadline_reminders(
    *,
    dry_run: bool = False,
    actor=None,
    request=None,
    max_rows_per_section: int = 25,
) -> dict:
    """
    Skanuje zbliżające się terminy ważności, wygasłe (nieodebrane) dostępy,
    otwarte przeglądy okresowe oraz aktywne uprawnienia kont nieaktywnych,
    a następnie wysyła zbiorcze powiadomienia HTML do właściwych osób.
    """
    from apps.accounts.models import Role, User
    from apps.audit.services import log_audit_event
    from apps.entitlements.models import Entitlement
    from apps.entitlements.services import refresh_entitlement_expiry_statuses
    from apps.lifecycle.models import AccessReview

    warning_days = get_int_setting("expiring_warning_days", 30)
    review_days = get_int_setting("review_reminder_days_before", 14)
    today = timezone.localdate()
    review_limit = today + timedelta(days=review_days)

    status_updated = refresh_entitlement_expiry_statuses(warning_days=warning_days) if not dry_run else 0

    superadmins = list(
        User.objects.filter(
            role_assignments__role__code=Role.CODE_SUPERADMIN,
            role_assignments__is_active=True,
            is_active=True,
        ).distinct()
    )

    buckets: dict[str, dict] = {}

    # 1. Dostępy wygasające wkrótce
    expiring_qs = (
        Entitlement.objects.filter(status=Entitlement.STATUS_EXPIRING)
        .select_related("user", "user__org_unit", "user__org_unit__manager", "system", "system__owner", "system_role")
        .order_by("valid_until")
    )
    for ent in expiring_qs:
        row = (
            f"{ent.system.name} / {ent.system_role.name}",
            ent.user.get_full_display_name(),
            ent.user.org_unit.short_name if ent.user.org_unit else "—",
            str(ent.valid_until) if ent.valid_until else "—",
            "Rozważ przedłużenie lub odebranie dostępu",
        )
        recipients = [ent.user, ent.system.owner]
        if ent.user.org_unit and ent.user.org_unit.manager:
            recipients.append(ent.user.org_unit.manager)
        for rec in recipients:
            b = _collect_user_bucket(buckets, rec)
            if b:
                b["expiring"][str(ent.id)] = row

    # 2. Dostępy wygasłe – nadal nieodebrane
    expired_qs = (
        Entitlement.objects.filter(status=Entitlement.STATUS_EXPIRED_NOT_REVOKED)
        .select_related("user", "user__org_unit", "system", "system__owner", "system_role")
        .prefetch_related("system__administrators")
        .order_by("valid_until")
    )
    for ent in expired_qs:
        row = (
            f"{ent.system.name} / {ent.system_role.name}",
            ent.user.get_full_display_name(),
            ent.user.org_unit.short_name if ent.user.org_unit else "—",
            str(ent.valid_until) if ent.valid_until else "Po terminie",
            "Złóż wniosek o odebranie lub potwierdź cofnięcie dostępu",
        )
        recipients = [ent.user, ent.system.owner, *superadmins, *list(ent.system.administrators.all())]
        for rec in recipients:
            b = _collect_user_bucket(buckets, rec)
            if b:
                b["expired"][str(ent.id)] = row

    # 3. Otwarte przeglądy uprawnień (zbliżające się lub po terminie)
    reviews_qs = (
        AccessReview.objects.filter(status="OPEN", due_date__lte=review_limit)
        .select_related("system", "owner", "system__owner")
        .order_by("due_date")
    )
    for rev in reviews_qs:
        is_overdue = rev.due_date < today
        row = (
            rev.title or f"Przegląd: {rev.system.name}",
            rev.system.name,
            f"Do {rev.due_date}",
            "PO TERMINIE" if is_overdue else f"Za {(rev.due_date - today).days} dni",
            "Przeprowadź weryfikację dostępów",
        )
        recipients = [rev.owner or rev.system.owner, *superadmins]
        for rec in recipients:
            b = _collect_user_bucket(buckets, rec)
            if b:
                b["reviews"][str(rev.id)] = row

    # 4. Nieaktywne konta posiadające nieodebrane dostępy
    inactive_qs = (
        Entitlement.objects.filter(user__is_active=False)
        .exclude(status=Entitlement.STATUS_REVOKED)
        .select_related("user", "user__org_unit", "system", "system_role")
        .prefetch_related("system__administrators")
        .order_by("user__last_name", "system__name")
    )
    for ent in inactive_qs:
        row = (
            f"{ent.system.name} / {ent.system_role.name}",
            ent.user.get_full_display_name(),
            ent.user.org_unit.short_name if ent.user.org_unit else "—",
            ent.get_status_display(),
            "Konto nieaktywne – uruchom offboarding lub odbierz dostęp",
        )
        recipients = [*superadmins, *list(ent.system.administrators.all())]
        for rec in recipients:
            b = _collect_user_bucket(buckets, rec)
            if b:
                b["inactive"][str(ent.id)] = row

    sent_count = 0
    error_count = 0
    recipients_preview = []

    for b in buckets.values():
        user = b["user"]
        sections = []
        summary_cards = []

        def _add_section(items_dict, title, description, columns, accent):
            if not items_dict:
                return
            all_rows = list(items_dict.values())
            shown = all_rows[:max_rows_per_section]
            truncated = (
                f"Wyświetlono {len(shown)} z {len(all_rows)} pozycji. Pełna lista dostępna w aplikacji."
                if len(all_rows) > len(shown)
                else ""
            )
            sections.append(
                {
                    "title": title,
                    "description": description,
                    "columns": columns,
                    "rows": shown,
                    "accent": accent,
                    "truncated_note": truncated,
                }
            )
            summary_cards.append({"count": len(all_rows), "label": title.split(" (")[0], "color": accent})

        _add_section(
            b["expired"],
            "Dostępy wygasłe – nieodebrane",
            "Upłynęła data ważności uprawnień, ale dostęp nie został jeszcze potwierdzony jako odebrany.",
            ["System / Rola", "Osoba", "Komórka", "Ważne do", "Zalecane działanie"],
            "#b91c1c",
        )
        _add_section(
            b["inactive"],
            "Dostępy osób nieaktywnych",
            "Konta wyłączone lub nieaktywne, które nadal posiadają nieodebrane uprawnienia w ewidencji.",
            ["System / Rola", "Osoba", "Komórka", "Status", "Zalecane działanie"],
            "#991b1b",
        )
        _add_section(
            b["reviews"],
            "Przeglądy okresowe uprawnień",
            "Otwarte recertyfikacje dostępów ze zbliżającym się lub przekroczonym terminem realizacji.",
            ["Przegląd", "System", "Termin", "Stan", "Zalecane działanie"],
            "#d97706",
        )
        _add_section(
            b["expiring"],
            "Dostępy wygasające wkrótce",
            f"Uprawnienia, których data ważności upływa w ciągu najbliższych {warning_days} dni.",
            ["System / Rola", "Osoba", "Komórka", "Ważne do", "Zalecane działanie"],
            "#0f223d",
        )

        if not sections:
            continue

        total_items = sum(len(b[k]) for k in ("expiring", "expired", "reviews", "inactive"))
        has_critical = bool(b["expired"] or b["inactive"])
        severity = "danger" if has_critical else "warning"
        subject = f"Przypomnienie o terminach i dostępach ({total_items} poz.)"

        recipients_preview.append(
            {
                "username": user.username,
                "email": user.email,
                "expired": len(b["expired"]),
                "inactive": len(b["inactive"]),
                "reviews": len(b["reviews"]),
                "expiring": len(b["expiring"]),
            }
        )

        if dry_run:
            continue

        ok, _msg = send_templated_email(
            subject=subject,
            headline=f"Podsumowanie terminów i dostępów wymagających uwagi ({today})",
            intro=(
                f"Dzień dobry {user.get_full_display_name()}, poniżej znajduje się zestawienie "
                "terminów ważności uprawnień, przeglądów okresowych oraz kont wymagających reakcji "
                "w systemie eUprawnienia KP PSP Oświęcim."
            ),
            recipients=[user.email],
            cta_label="Przejdź do ewidencji uprawnień",
            cta_url="/entitlements",
            severity=severity,
            badge_label="Raport terminów",
            template_name="emails/digest_email.html",
            extra_context={
                "summary_cards": summary_cards,
                "sections": sections,
            },
            force=True,
        )
        if ok:
            sent_count += 1
            Notification.objects.create(
                recipient=user,
                event_type="DEADLINE_REMINDER_DIGEST",
                title=subject,
                message=(
                    f"Wygasłe: {len(b['expired'])}, nieaktywne konta: {len(b['inactive'])}, "
                    f"przeglądy: {len(b['reviews'])}, wygasające: {len(b['expiring'])}."
                ),
                target_url="/entitlements",
            )
        else:
            error_count += 1

    result = {
        "dry_run": dry_run,
        "date": str(today),
        "status_refreshed_count": status_updated,
        "recipients_count": len(recipients_preview),
        "sent_count": sent_count,
        "error_count": error_count,
        "recipients": recipients_preview,
    }
    if not dry_run:
        log_audit_event(
            action="DEADLINE_REMINDERS_SENT",
            actor=actor,
            object_type="SMTP",
            result="SUCCESS" if error_count == 0 else "FAILURE",
            metadata={
                "recipients_count": len(recipients_preview),
                "sent_count": sent_count,
                "error_count": error_count,
                "status_refreshed_count": status_updated,
            },
            request=request,
        )
    return result
