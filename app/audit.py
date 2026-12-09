import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any


class AuditIntegrityError(Exception):
    pass


class AuditLog:
    def __init__(self, path: Path):
        self.path = path
        self._lock = Lock()

    @staticmethod
    def _digest(entry: dict[str, Any]) -> str:
        canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _read_verified_entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []

        entries = []
        previous_hash = "0" * 64
        try:
            with self.path.open("r", encoding="utf-8") as audit_file:
                for expected_sequence, line in enumerate(audit_file, start=1):
                    entry = json.loads(line)
                    entry_hash = entry.pop("entry_hash")
                    if (
                        entry.get("sequence") != expected_sequence
                        or entry.get("previous_hash") != previous_hash
                        or self._digest(entry) != entry_hash
                    ):
                        raise AuditIntegrityError("Audit chain verification failed.")
                    entry["entry_hash"] = entry_hash
                    entries.append(entry)
                    previous_hash = entry_hash
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
            raise AuditIntegrityError("Audit chain verification failed.") from error
        return entries

    def append(
        self,
        event: str,
        report_id: str,
        actor: str,
        decision: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            entries = self._read_verified_entries()
            previous_hash = entries[-1]["entry_hash"] if entries else "0" * 64
            entry = {
                "sequence": len(entries) + 1,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "report_id": report_id,
                "actor": actor,
                "decision": decision,
                "previous_hash": previous_hash,
            }
            entry["entry_hash"] = self._digest(entry)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as audit_file:
                audit_file.write(json.dumps(entry, sort_keys=True) + "\n")
            return entry

    def verify(self) -> dict[str, Any]:
        with self._lock:
            entries = self._read_verified_entries()
            return {
                "valid": True,
                "entry_count": len(entries),
                "head_hash": entries[-1]["entry_hash"] if entries else None,
            }
