import hashlib
import json
from django.db import transaction
from apps.core.middleware import get_client_ip
from .models import AuditEvent

SENSITIVE_KEYS = {
    "password",
    "haslo",
    "secret",
    "token",
    "csrf",
    "authorization",
    "bind_password",
    "api_key",
    "private_key",
}


def sanitize_metadata(data):
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            if any(s in str(k).lower() for s in SENSITIVE_KEYS):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = sanitize_metadata(v)
        return cleaned
    if isinstance(data, list):
        return [sanitize_metadata(i) for i in data]
    return data


def compute_entry_hash(prev_hash: str, payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    raw = f"{prev_hash}|{canonical}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def log_audit_event(
    *,
    action: str,
    actor=None,
    actor_username: str = "",
    object_type: str = "",
    object_id: str = "",
    result: str = "SUCCESS",
    metadata: dict | None = None,
    request=None,
    correlation_id: str = "",
):
    if actor and not actor_username:
        actor_username = getattr(actor, "username", "")
    if request:
        if not correlation_id:
            correlation_id = getattr(request, "correlation_id", "")
        ip_address = get_client_ip(request)
    else:
        ip_address = ""

    clean_meta = sanitize_metadata(metadata or {})

    with transaction.atomic():
        last = AuditEvent.objects.order_by("-created_at", "-id").first()
        prev_hash = last.entry_hash if last else "GENESIS"
        payload = {
            "actor_username": actor_username,
            "action": action,
            "object_type": object_type,
            "object_id": str(object_id),
            "result": result,
            "correlation_id": correlation_id,
            "ip_address": ip_address,
            "metadata": clean_meta,
        }
        entry_hash = compute_entry_hash(prev_hash, payload)
        return AuditEvent.objects.create(
            actor=actor if (actor and getattr(actor, "pk", None)) else None,
            actor_username=actor_username,
            action=action,
            object_type=object_type,
            object_id=str(object_id),
            result=result,
            correlation_id=correlation_id,
            ip_address=ip_address,
            metadata=clean_meta,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )


def verify_audit_chain() -> dict:
    events = list(AuditEvent.objects.order_by("created_at", "id"))
    prev_hash = "GENESIS"
    for idx, ev in enumerate(events):
        if ev.prev_hash != prev_hash:
            return {
                "valid": False,
                "checked_count": idx + 1,
                "broken_event_id": str(ev.id),
                "reason": "Przerwany łańcuch skrótów (niezgodny prev_hash).",
            }
        payload = {
            "actor_username": ev.actor_username,
            "action": ev.action,
            "object_type": ev.object_type,
            "object_id": ev.object_id,
            "result": ev.result,
            "correlation_id": ev.correlation_id,
            "ip_address": ev.ip_address,
            "metadata": ev.metadata,
        }
        expected = compute_entry_hash(ev.prev_hash, payload)
        if ev.entry_hash != expected:
            return {
                "valid": False,
                "checked_count": idx + 1,
                "broken_event_id": str(ev.id),
                "reason": "Niezgodna suma kontrolna SHA-256 zdarzenia.",
            }
        prev_hash = ev.entry_hash
    return {
        "valid": True,
        "checked_count": len(events),
        "broken_event_id": None,
        "reason": "Integralność dziennika audytowego zweryfikowana poprawnie.",
    }
