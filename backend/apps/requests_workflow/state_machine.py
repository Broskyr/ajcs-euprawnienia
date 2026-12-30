"""Kontrolowana maszyna stanów pozycji wniosku i obliczanie statusu zbiorczego."""

STATUS_DRAFT = "DRAFT"
STATUS_PENDING_APPROVAL = "PENDING_APPROVAL"
STATUS_RETURNED = "RETURNED"
STATUS_REJECTED = "REJECTED"
STATUS_APPROVED = "APPROVED"
STATUS_PENDING_FULFILLMENT = "PENDING_FULFILLMENT"
STATUS_IN_PROGRESS = "IN_PROGRESS"
STATUS_FULFILLMENT_ISSUE = "FULFILLMENT_ISSUE"
STATUS_FULFILLED = "FULFILLED"
STATUS_CANCELLED = "CANCELLED"

ITEM_STATUS_CHOICES = [
    (STATUS_DRAFT, "Robocza"),
    (STATUS_PENDING_APPROVAL, "Oczekuje na akceptację"),
    (STATUS_RETURNED, "Zwrócona do poprawy"),
    (STATUS_REJECTED, "Odrzucona"),
    (STATUS_APPROVED, "Zatwierdzona"),
    (STATUS_PENDING_FULFILLMENT, "Oczekuje na realizację"),
    (STATUS_IN_PROGRESS, "W realizacji"),
    (STATUS_FULFILLMENT_ISSUE, "Problem z realizacją"),
    (STATUS_FULFILLED, "Zrealizowana"),
    (STATUS_CANCELLED, "Anulowana"),
]

AGGREGATE_STATUS_CHOICES = [
    ("DRAFT", "Roboczy"),
    ("PENDING_APPROVAL", "Oczekuje na akceptację"),
    ("RETURNED", "Zwrócony do poprawy"),
    ("REJECTED", "Odrzucony"),
    ("PARTIALLY_APPROVED", "Częściowo zatwierdzony"),
    ("IN_FULFILLMENT", "W realizacji"),
    ("FULFILLMENT_ISSUE", "Problem z realizacją"),
    ("PARTIALLY_FULFILLED", "Częściowo zrealizowany (w toku)"),
    ("PARTIALLY_COMPLETED", "Zakończony częściowo"),
    ("COMPLETED", "Zakończony"),
    ("CANCELLED", "Anulowany"),
]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    STATUS_DRAFT: {STATUS_PENDING_APPROVAL, STATUS_CANCELLED},
    STATUS_PENDING_APPROVAL: {
        STATUS_APPROVED,
        STATUS_RETURNED,
        STATUS_REJECTED,
        STATUS_CANCELLED,
    },
    STATUS_RETURNED: {STATUS_PENDING_APPROVAL, STATUS_CANCELLED},
    STATUS_APPROVED: {STATUS_PENDING_FULFILLMENT},
    STATUS_PENDING_FULFILLMENT: {
        STATUS_IN_PROGRESS,
        STATUS_FULFILLMENT_ISSUE,
        STATUS_FULFILLED,
    },
    STATUS_IN_PROGRESS: {STATUS_FULFILLED, STATUS_FULFILLMENT_ISSUE},
    STATUS_FULFILLMENT_ISSUE: {
        STATUS_IN_PROGRESS,
        STATUS_FULFILLED,
        STATUS_CANCELLED,
    },
    STATUS_REJECTED: set(),
    STATUS_FULFILLED: set(),
    STATUS_CANCELLED: set(),
}

TERMINAL_ITEM_STATUSES = {STATUS_FULFILLED, STATUS_REJECTED, STATUS_CANCELLED}
COMPLETION_PDF_AGGREGATE_STATUSES = {"COMPLETED", "PARTIALLY_COMPLETED"}


def can_transition(status_before: str, status_after: str) -> bool:
    return status_after in ALLOWED_TRANSITIONS.get(status_before, set())


def calculate_aggregate_status(statuses: list[str]) -> str:
    if not statuses:
        return "DRAFT"

    sset = set(statuses)

    if sset == {STATUS_DRAFT}:
        return "DRAFT"
    if sset == {STATUS_CANCELLED}:
        return "CANCELLED"
    if sset == {STATUS_REJECTED}:
        return "REJECTED"

    # Wszystkie pozycje w stanach końcowych
    if sset.issubset(TERMINAL_ITEM_STATUSES):
        has_fulfilled = STATUS_FULFILLED in sset
        has_rejected = STATUS_REJECTED in sset
        if has_fulfilled and not has_rejected:
            return "COMPLETED"
        if has_fulfilled and has_rejected:
            return "PARTIALLY_COMPLETED"
        return "REJECTED"

    if STATUS_RETURNED in sset:
        return "RETURNED"
    if STATUS_FULFILLMENT_ISSUE in sset:
        return "FULFILLMENT_ISSUE"
    if STATUS_FULFILLED in sset:
        return "PARTIALLY_FULFILLED"
    if any(
        s in sset
        for s in (STATUS_IN_PROGRESS, STATUS_PENDING_FULFILLMENT, STATUS_APPROVED)
    ):
        if STATUS_PENDING_APPROVAL in sset or STATUS_REJECTED in sset:
            return "PARTIALLY_APPROVED"
        return "IN_FULFILLMENT"

    return "PENDING_APPROVAL"
