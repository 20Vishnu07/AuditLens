import json

import pytest

from app.audit import AuditIntegrityError, AuditLog


def test_audit_log_is_hash_chained_and_verifiable(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    first = log.append("analysis_created", "report-1", "system")
    second = log.append("human_review_recorded", "report-1", "SYN-OFFICER-01", "approve")

    assert second["previous_hash"] == first["entry_hash"]
    assert log.verify() == {
        "valid": True,
        "entry_count": 2,
        "head_hash": second["entry_hash"],
    }


def test_audit_log_refuses_to_extend_tampered_chain(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.append("analysis_created", "report-1", "system")
    entry = json.loads(path.read_text(encoding="utf-8"))
    entry["actor"] = "changed"
    path.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    with pytest.raises(AuditIntegrityError):
        log.append("human_review_recorded", "report-1", "SYN-OFFICER-01", "approve")
