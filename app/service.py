import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.documents import ProcessedDocument


MOCK_INSTITUTION_RECORDS = {
    "SYN-EDU-001": {
        "institution_id": "SYN-EDU-001",
        "record_status": "sample_active",
        "source": "AuditLens built-in synthetic registry",
    }
}
RULE_PACK_PATH = Path(__file__).with_name("rules.json")


def load_rule_pack() -> dict[str, Any]:
    with RULE_PACK_PATH.open("r", encoding="utf-8") as rule_file:
        return json.load(rule_file)


def analyze_documents(documents: list[ProcessedDocument]) -> dict[str, Any]:
    rule_pack = load_rule_pack()
    report_id = str(uuid.uuid4())
    findings = []
    field_sources: dict[str, list[dict[str, Any]]] = {}
    consistency_rule = next(
        rule for rule in rule_pack["rules"] if rule["id"] == "CONSISTENCY-001"
    )
    for document in documents:
        for field_name, extracted in document.fields.items():
            field_sources.setdefault(field_name, []).append(
                {
                    "value": extracted["value"],
                    "filename": document.filename,
                    "evidence": extracted["evidence"],
                }
            )

    for field_name in consistency_rule["fields"]:
        sources = field_sources.get(field_name, [])
        distinct_values = {source["value"].casefold() for source in sources}
        if len(distinct_values) > 1:
            findings.append(
                {
                    "rule_id": "CONSISTENCY-001",
                    "title": "Cross-document field inconsistency",
                    "severity": "review",
                    "status": "flag",
                    "field": field_name,
                    "message": f"Extracted {field_name.replace('_', ' ')} values differ between documents.",
                    "evidence": [
                        {
                            "filename": source["filename"],
                            "value": source["value"],
                            "locations": source["evidence"],
                        }
                        for source in sources
                    ],
                    "regulatory_conclusion": False,
                }
            )

    hashes = [document.sha256 for document in documents]
    duplicates = {digest for digest in hashes if hashes.count(digest) > 1}
    for document in documents:
        if document.sha256 in duplicates:
            findings.append(
                {
                    "rule_id": "DOCUMENT-001",
                    "title": "Repeated document checksum",
                    "severity": "review",
                    "status": "flag",
                    "message": "This file's bytes match another uploaded file; review whether the repetition is expected.",
                    "evidence": [{"filename": document.filename, "sha256": document.sha256}],
                    "regulatory_conclusion": False,
                }
            )
        if document.extraction_status == "text_unavailable":
            findings.append(
                {
                    "rule_id": "EXTRACTION-001",
                    "title": "Text extraction unavailable",
                    "severity": "information",
                    "status": "not_assessed",
                    "message": (
                        "No text was extracted and OCR is not implemented. "
                        "An officer must inspect this document; no fields were assessed."
                    ),
                    "evidence": [{"filename": document.filename, "page": 1}],
                    "regulatory_conclusion": False,
                }
            )

    institution_id = next(
        (
            document.fields["institution_id"]["value"]
            for document in documents
            if "institution_id" in document.fields
        ),
        None,
    )
    authority_record = MOCK_INSTITUTION_RECORDS.get(institution_id)
    if institution_id is None:
        verification = {
            "status": "not_assessed",
            "mock": True,
            "adapter": "synthetic_registry",
            "message": "No institution ID was extracted for the mock lookup.",
        }
    elif authority_record:
        verification = {
            "status": "mock_match",
            "mock": True,
            "adapter": "synthetic_registry",
            "record": authority_record,
            "message": "Matched a built-in synthetic record; no authority was contacted.",
        }
    else:
        verification = {
            "status": "mock_no_record",
            "mock": True,
            "adapter": "synthetic_registry",
            "message": "No matching built-in synthetic record; this is not an external verification.",
        }

    report_documents = [
        document.public_view(duplicate=document.sha256 in duplicates)
        for document in documents
    ]
    return {
        "report_id": report_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "awaiting_human_review",
        "notice": (
            "Prototype output for synthetic/demo use. Flags are evidence for human review, "
            "not a compliance determination, authenticity finding, or approval decision."
        ),
        "rule_pack": {
            "id": rule_pack["id"],
            "label": rule_pack["label"],
            "basis": rule_pack["basis"],
        },
        "documents": report_documents,
        "findings": findings,
        "authority_verification": verification,
        "authenticity_review": {
            "status": "preliminary_indicators_only",
            "message": (
                "Checksum repetition, PDF metadata presence, and QR-like text are indicators only. "
                "Digital signature verification, QR validation, and forgery detection are not implemented."
            ),
            "human_verification_required": True,
        },
        "human_review": {
            "status": "pending",
            "decision": None,
            "officer_id": None,
            "senior_approval": False,
        },
        "summary": {
            "document_count": len(documents),
            "flag_count": sum(finding["status"] == "flag" for finding in findings),
            "not_assessed_count": sum(
                finding["status"] == "not_assessed" for finding in findings
            ),
        },
    }
