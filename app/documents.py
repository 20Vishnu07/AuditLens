import hashlib
import re
from dataclasses import dataclass
from typing import Any

import pymupdf as fitz


FIELD_LABELS = {
    "application id": "application_id",
    "institution id": "institution_id",
    "academic year": "academic_year",
    "faculty count": "faculty_count",
}
FIELD_PATTERN = re.compile(
    r"^\s*(Application ID|Institution ID|Academic Year|Faculty Count)\s*:\s*(.*?)\s*$",
    re.IGNORECASE,
)
IMAGE_TYPES = {"image/png", "image/jpeg", "image/tiff", "image/webp"}
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024


@dataclass
class ProcessedDocument:
    filename: str
    media_type: str
    sha256: str
    classification: str
    extraction_status: str
    fields: dict[str, dict[str, Any]]
    metadata: dict[str, str]
    pages: int
    text: str

    def public_view(self, duplicate: bool = False) -> dict[str, Any]:
        return {
            "filename": self.filename,
            "media_type": self.media_type,
            "sha256": self.sha256,
            "classification": self.classification,
            "extraction_status": self.extraction_status,
            "page_count": self.pages,
            "fields": self.fields,
            "indicators": {
                "duplicate_checksum": duplicate,
                "pdf_metadata_present": bool(self.metadata),
                "qr_like_marker_or_url_text_present": bool(
                    re.search(r"\b(?:https?://|QR\s*[:=])", self.text, re.IGNORECASE)
                ),
                "digital_signature_verification": "not_implemented",
            },
        }


def _classify(filename: str, text: str) -> str:
    content = f"{filename} {text}".lower()
    if "faculty" in content or "staff" in content:
        return "faculty_statement"
    if "application" in content or "eoa" in content or "approval" in content:
        return "application"
    if "infrastructure" in content or "building" in content:
        return "infrastructure_statement"
    return "unclassified"


def _extract_fields(lines: list[tuple[str, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    fields: dict[str, dict[str, Any]] = {}
    for line, location in lines:
        match = FIELD_PATTERN.match(line)
        if match and match.group(2):
            key = FIELD_LABELS[match.group(1).lower()]
            fields.setdefault(key, {"value": match.group(2).strip(), "evidence": []})
            fields[key]["evidence"].append(
                {
                    "page": location["page"],
                    "bbox": location["bbox"],
                    "text": line.strip(),
                }
            )
    return fields


def process_upload(
    filename: str,
    media_type: str,
    content: bytes,
) -> ProcessedDocument:
    if not filename or not content or len(content) > MAX_DOCUMENT_BYTES:
        raise ValueError("Each document must have a filename and be at most 10 MiB.")
    digest = hashlib.sha256(content).hexdigest()
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if media_type == "application/pdf" or extension == "pdf":
        try:
            pdf = fitz.open(stream=content, filetype="pdf")
        except (fitz.FileDataError, RuntimeError) as error:
            raise ValueError(f"{filename} is not a readable PDF.") from error
        with pdf:
            text_parts = []
            lines = []
            for page_number, page in enumerate(pdf, start=1):
                page_dict = page.get_text("dict")
                for block in page_dict.get("blocks", []):
                    for line in block.get("lines", []):
                        spans = line.get("spans", [])
                        text = "".join(span.get("text", "") for span in spans)
                        text_parts.append(text)
                        if text.strip():
                            boxes = [span["bbox"] for span in spans if span.get("text", "").strip()]
                            if boxes:
                                lines.append(
                                    (
                                        text,
                                        {
                                            "page": page_number,
                                            "bbox": [
                                                min(box[0] for box in boxes),
                                                min(box[1] for box in boxes),
                                                max(box[2] for box in boxes),
                                                max(box[3] for box in boxes),
                                            ],
                                        },
                                    )
                                )
            text = "\n".join(text_parts)
            metadata = {
                str(key): str(value)
                for key, value in (pdf.metadata or {}).items()
                if value
            }
            return ProcessedDocument(
                filename=filename,
                media_type="application/pdf",
                sha256=digest,
                classification=_classify(filename, text),
                extraction_status="text_extracted" if text.strip() else "text_unavailable",
                fields=_extract_fields(lines),
                metadata=metadata,
                pages=len(pdf),
                text=text,
            )

    if media_type in IMAGE_TYPES or extension in {"png", "jpg", "jpeg", "tif", "tiff", "webp"}:
        return ProcessedDocument(
            filename=filename,
            media_type=media_type,
            sha256=digest,
            classification="unclassified",
            extraction_status="text_unavailable",
            fields={},
            metadata={},
            pages=1,
            text="",
        )
    raise ValueError("Only PDF and PNG/JPEG/TIFF/WebP image documents are supported.")
