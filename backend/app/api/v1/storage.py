import mimetypes

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.engagement import Dispute, SupportTicket
from app.models.user import User, VerificationDocument
from app.services.storage import get_storage_backend, save_validated_upload

router = APIRouter(prefix="/storage", tags=["Storage"])

ALLOWED_PUBLIC_FOLDERS = {"products", "farms", "avatars", "quality"}


@router.post("/upload/public")
async def upload_public_image(
    folder: str = Form(default="products"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if folder not in ALLOWED_PUBLIC_FOLDERS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload folder.")
    stored = await save_validated_upload(file, scope="public", folder=folder, allow_pdf=False)

    if folder == "avatars":
        current_user.avatar_url = stored.public_url
        db.commit()

    return {
        "image_url": stored.public_url,
        "storage_key": stored.storage_key,
        "mime_type": stored.mime_type,
        "file_size": stored.file_size,
    }


@router.get("/public/{folder}/{filename}")
def serve_public_file(folder: str, filename: str):
    if folder not in ALLOWED_PUBLIC_FOLDERS or "/" in filename or ".." in filename:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    key = f"public/{folder}/{filename}"
    backend = get_storage_backend()
    data = backend.read_bytes(key)
    mime, _ = mimetypes.guess_type(filename)
    return Response(
        content=data,
        media_type=mime or "application/octet-stream",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/private/verification/{doc_id}")
def download_private_verification_doc(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(VerificationDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    is_owner = current_user.farmer_profile is not None and current_user.farmer_profile.id == doc.farmer_id
    if current_user.role != "admin" and not is_owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this document.")

    data = get_storage_backend().read_bytes(doc.file_key)
    return Response(
        content=data,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'inline; filename="{doc.original_filename}"'},
    )


@router.get("/private/evidence/{entity_type}/{entity_id}")
def download_private_evidence(
    entity_type: str,
    entity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    file_key = None
    allowed = current_user.role == "admin"

    if entity_type == "ticket":
        ticket = db.get(SupportTicket, entity_id)
        if not ticket or not ticket.evidence_file_key:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
        if ticket.user_id == current_user.id:
            allowed = True
        file_key = ticket.evidence_file_key
    elif entity_type == "dispute":
        dispute = db.get(Dispute, entity_id)
        if not dispute or not dispute.evidence_file_key:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
        if current_user.id in (dispute.raised_by, dispute.against_user_id):
            allowed = True
        file_key = dispute.evidence_file_key
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported evidence type.")

    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this evidence.")

    data = get_storage_backend().read_bytes(file_key)
    mime, _ = mimetypes.guess_type(file_key)
    return Response(content=data, media_type=mime or "application/octet-stream")
