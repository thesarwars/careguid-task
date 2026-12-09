"""Turn uploaded files into Document rows (validation + hashing + duplicate detection)."""

import uuid
from dataclasses import dataclass

from django.core.files.uploadedfile import UploadedFile

from documentsio.choices import DocumentStatus, ProcessingStage
from documentsio.models import Document

from .errors import DocumentProcessingError
from .events import log_event
from .hashing import sha256_of
from .upload_validation import detect_file


@dataclass
class Rejected:
    filename: str
    reason: str


def attach_upload(owner, upload: UploadedFile, batch_id: uuid.UUID) -> Document:
    detected = detect_file(upload, upload.name, upload.size)
    digest = sha256_of(upload)
    duplicate_of = (
        Document.objects.filter(owner=owner, sha256=digest).order_by("created_at").first()
    )
    document = Document(
        owner=owner,
        batch_id=batch_id,
        original_name=(upload.name or "upload")[:255],
        file_type=detected.file_type,
        mime_type=detected.mime_type,
        size_bytes=upload.size,
        sha256=digest,
        duplicate_of=duplicate_of,
        status=DocumentStatus.QUEUED,
    )
    document.file.save(upload.name, upload, save=False)
    document.save()
    log_event(
        document,
        ProcessingStage.UPLOAD,
        "File uploaded" + (f" (same content as {duplicate_of.original_name})" if duplicate_of else ""),
        details={"size_bytes": upload.size, "mime_type": detected.mime_type},
    )
    return document


def attach_many(owner, uploads: list[UploadedFile]) -> tuple[uuid.UUID, list[Document], list[Rejected]]:
    batch_id = uuid.uuid4()
    accepted: list[Document] = []
    rejected: list[Rejected] = []
    for upload in uploads:
        try:
            accepted.append(attach_upload(owner, upload, batch_id))
        except DocumentProcessingError as exc:
            rejected.append(Rejected(upload.name, str(exc)))
    return batch_id, accepted, rejected
