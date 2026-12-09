import base64
import json

import pymupdf as fitz
from fastapi.testclient import TestClient

from app.main import create_app


def pdf_bytes(*lines: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(lines):
        page.insert_text((72, 72 + index * 24), line, fontsize=11)
    content = document.tobytes()
    document.close()
    return content


def test_analyze_reports_mismatch_and_keeps_mock_and_review_gates(tmp_path):
    client = TestClient(create_app(tmp_path / "audit.jsonl"))
    application = pdf_bytes(
        "Application",
        "Application ID: SYN-APP-1",
        "Institution ID: SYN-EDU-001",
        "Academic Year: 2026-27",
        "Faculty Count: 24",
    )
    faculty = pdf_bytes(
        "Faculty Statement",
        "Application ID: SYN-APP-1",
        "Institution ID: SYN-EDU-001",
        "Academic Year: 2026-27",
        "Faculty Count: 23",
    )

    response = client.post(
        "/api/v1/analyze",
        files=[
            ("files", ("application.pdf", application, "application/pdf")),
            ("files", ("faculty.pdf", faculty, "application/pdf")),
        ],
    )

    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "awaiting_human_review"
    assert report["authority_verification"]["mock"] is True
    assert report["authority_verification"]["status"] == "mock_match"
    mismatch = next(item for item in report["findings"] if item["rule_id"] == "CONSISTENCY-001")
    assert mismatch["field"] == "faculty_count"
    assert all(item["locations"][0]["page"] == 1 for item in mismatch["evidence"])

    rejected_without_approval = client.post(
        f"/api/v1/reports/{report['report_id']}/review",
        json={"decision": "reject", "officer_id": "SYN-OFFICER-01"},
    )
    assert rejected_without_approval.status_code == 422
    assert client.get(f"/api/v1/reports/{report['report_id']}").json()["status"] == "awaiting_human_review"

    reviewed = client.post(
        f"/api/v1/reports/{report['report_id']}/review",
        json={
            "decision": "reject",
            "officer_id": "SYN-OFFICER-01",
            "senior_approval": True,
        },
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["human_review"]["decision"] == "reject"
    assert client.get("/api/v1/audit/verify").json()["entry_count"] == 2


def test_image_is_not_misrepresented_as_ocr_processed(tmp_path):
    client = TestClient(create_app(tmp_path / "audit.jsonl"))
    one_pixel_png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jf5sAAAAASUVORK5CYII="
    )
    response = client.post(
        "/api/v1/analyze",
        files=[("files", ("scan.png", one_pixel_png, "image/png"))],
    )

    assert response.status_code == 200
    report = response.json()
    assert report["documents"][0]["extraction_status"] == "text_unavailable"
    assert report["summary"]["not_assessed_count"] == 1
    assert report["findings"][0]["status"] == "not_assessed"


def test_scanned_pdf_without_selectable_text_is_not_assessed(tmp_path):
    client = TestClient(create_app(tmp_path / "audit.jsonl"))
    document = fitz.open()
    document.new_page()
    content = document.tobytes()
    document.close()

    response = client.post(
        "/api/v1/analyze",
        files=[("files", ("scanned-application.pdf", content, "application/pdf"))],
    )

    assert response.status_code == 200
    report = response.json()
    assert report["documents"][0]["extraction_status"] == "text_unavailable"
    assert report["summary"]["not_assessed_count"] == 1


def test_rejects_non_pdf_and_non_image_upload(tmp_path):
    client = TestClient(create_app(tmp_path / "audit.jsonl"))
    response = client.post(
        "/api/v1/analyze",
        files=[("files", ("notes.txt", b"not supported", "text/plain"))],
    )

    assert response.status_code == 422
    assert "Only PDF" in response.json()["detail"]


def test_dashboard_health_and_rules_are_available(tmp_path):
    client = TestClient(create_app(tmp_path / "audit.jsonl"))

    assert client.get("/").status_code == 200
    assert client.get("/health").json()["authority_adapter"] == "mock"
    rules = client.get("/api/v1/rules").json()
    assert rules["id"] == "AUDITLENS-DEMO-CONSISTENCY-1.0"
    assert "not an official AICTE Handbook" in rules["basis"]


def test_tampered_audit_log_prevents_review_decision(tmp_path):
    audit_path = tmp_path / "audit.jsonl"
    client = TestClient(create_app(audit_path))
    response = client.post(
        "/api/v1/analyze",
        files=[
            (
                "files",
                ("application.pdf", pdf_bytes("Application ID: SYN-APP-1"), "application/pdf"),
            )
        ],
    )
    report_id = response.json()["report_id"]
    entry = json.loads(audit_path.read_text(encoding="utf-8"))
    entry["actor"] = "tampered"
    audit_path.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    review = client.post(
        f"/api/v1/reports/{report_id}/review",
        json={"decision": "approve", "officer_id": "SYN-OFFICER-01"},
    )

    assert review.status_code == 503
    assert client.get(f"/api/v1/reports/{report_id}").json()["human_review"]["status"] == "pending"
