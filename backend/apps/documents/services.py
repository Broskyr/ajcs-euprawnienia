import base64
import hashlib
import io
import uuid
from pathlib import Path

import qrcode
from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone
from weasyprint import HTML

from apps.audit.services import log_audit_event
from apps.requests_workflow.models import Decision
from .models import Document


def _generate_qr_base64(url: str) -> str:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=6,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f2744", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def generate_request_pdf(access_request, actor=None, request=None) -> Document:
    """
    Generuje niezmienną wersję dokumentu PDF dla zakończonego wniosku.
    Nigdy nie nadpisuje wcześniej zapisanych dokumentów.
    """
    existing_count = access_request.documents.count()
    doc_seq = existing_count + 1
    safe_req_num = access_request.request_number.replace("/", "-")
    document_number = f"DOK-{safe_req_num}-W{access_request.current_version}-{doc_seq:02d}"

    verification_token = uuid.uuid4()
    verify_url = f"{settings.APP_BASE_URL}/documents/verify/{verification_token}"
    qr_base64 = _generate_qr_base64(verify_url)

    items = list(
        access_request.items.select_related("system", "system_role", "approver", "assigned_admin")
    )
    decisions = list(
        Decision.objects.filter(request_item__request=access_request)
        .select_related("request_item__system")
        .order_by("created_at")
    )

    generated_at = timezone.now()
    html_string = render_to_string(
        "documents/request_pdf.html",
        {
            "req": access_request,
            "items": items,
            "decisions": decisions,
            "document_number": document_number,
            "version_number": access_request.current_version,
            "verification_token": str(verification_token),
            "qr_base64": qr_base64,
            "generated_at": generated_at,
        },
    )

    pdf_bytes = HTML(string=html_string, base_url=str(settings.BASE_DIR)).write_pdf()
    sha256_hash = hashlib.sha256(pdf_bytes).hexdigest()

    docs_dir = Path(settings.MEDIA_ROOT) / "documents" / str(generated_at.year)
    docs_dir.mkdir(parents=True, exist_ok=True)
    file_path = docs_dir / f"{document_number}.pdf"
    file_path.write_bytes(pdf_bytes)

    doc = Document.objects.create(
        request=access_request,
        version_number=access_request.current_version,
        document_number=document_number,
        file_path=str(file_path),
        file_size=len(pdf_bytes),
        sha256_hash=sha256_hash,
        verification_token=verification_token,
        generated_by=actor,
    )

    log_audit_event(
        action="DOCUMENT_GENERATED",
        actor=actor,
        object_type="Document",
        object_id=str(doc.id),
        metadata={
            "document_number": document_number,
            "request_number": access_request.request_number,
            "sha256_hash": sha256_hash,
            "file_size": len(pdf_bytes),
        },
        request=request,
    )
    return doc
