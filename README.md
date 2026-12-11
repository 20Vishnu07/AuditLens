# AuditLens

AuditLens is an interview-ready prototype exploring document-review support for AICTE Regulation Bureau problem statement **SIH PS 26261**, focused on Extension of Approval (EoA) and approval changes.

This repository demonstrates a narrow, runnable review-support workflow. It does **not** make regulatory decisions, detect forgery, interpret current AICTE rules, or connect to AICTE systems. Use synthetic data only.

The [SIH_AuditLens.pdf concept deck](SIH_AuditLens.pdf) is included as project background. It describes the broader target concept; it is not evidence that every proposed capability is implemented in this repository.

## Problem and users

Application review can require officers to compare information across uploaded documents, find relevant evidence, and record a traceable review. AuditLens demonstrates how software can organize that work while leaving interpretation and decisions with human officers.

Intended users in the concept are application-review officers and senior approvers. The included browser workspace and seeded registry are a local demonstration, not an operational government service.

## MVP workflow

1. Upload up to 10 PDF/image documents (10 MiB each).
2. Extract selectable PDF text and a small set of explicitly labeled demo fields, including page and bounding-box evidence. Image files are accepted but marked `ocr_unavailable`; no OCR result is fabricated.
3. Classify documents with simple filename/text heuristics.
4. Run a versioned, deterministic demo rule pack that flags cross-document differences, repeated file checksums, and unavailable extraction. These checks are not Handbook requirements or compliance conclusions.
5. Query a built-in **synthetic-only mock registry**. It makes no network request and cannot verify real institutions.
6. Present preliminary authenticity indicators and evidence for a human officer; record a simulated review. A simulated rejection requires senior approval.
7. Append analysis and review events to a local hash-chained audit log.

The demo deliberately does not automate approval/rejection. Human review is required, and no response should be treated as an official decision.

## Repository status and target design

The runnable code in this repository is an MVP, not the full system described by the project concept. In particular, its rule pack is **not based on the official AICTE Handbook**. The concept's planned Handbook-backed checks, corrective suggestions, and hierarchical officer accounts with comments are target capabilities, not implemented features.

| Area | Implemented in this repository | Target design |
|---|---|---|
| Rules | Deterministic demo checks for cross-document differences, duplicate checksums, and unavailable text extraction; no official Handbook interpretation | Versioned AICTE Handbook rules that identify a mismatch, cite its source rule, and suggest a correction |
| Pydantic | Validates the simulated review-request payload; it does not evaluate Handbook rules or generate suggestions | Validate structured application data alongside the rule-evaluation workflow |
| Officer workflow | Unauthenticated, in-process simulated review endpoint; no comment field or officer hierarchy | Hierarchical officer logins, review comments, and handoffs between review levels |
| Document processing | PyMuPDF extracts selectable PDF text; no OCR | Broader extraction, including OCR, with evidence linked to findings |
| Additional stack items proposed by the SIH concept deck | React, PostgreSQL, PaddleOCR, pyHanko/OpenCV, JWT, and AES-GCM are not present in this repository | These were proposed in the deck, not verified or implemented as part of this MVP |

See [the implemented MVP diagram and separate target-design diagrams](docs/architecture.md). The target diagrams are proposals and do not change the capabilities or limitations of the code in this repository.

## Architecture

The diagram below describes the **implemented MVP**; the proposed target design is documented separately in [the architecture diagrams](docs/architecture.md).

```text
Browser dashboard / REST API
              |
       FastAPI application
              |
       In-memory analysis
        /      |       \
 PDF text   JSON rule   synthetic
 extraction   pack      authority adapter
        \      |       /
     evidence-linked report
              |
       human review gate
              |
  local hash-chained audit log
```

The application is a local modular monolith:

- `app/main.py` — FastAPI routes and simulated officer-review gate.
- `app/documents.py` — PDF text extraction, field evidence, basic classification, and non-conclusive indicators.
- `app/service.py` — deterministic comparisons, mock authority lookup, and report assembly.
- `app/rules.json` — versioned demonstration rules; no invented regulatory thresholds.
- `app/audit.py` — append-only local JSONL events with a SHA-256 hash chain and verification endpoint.
- `app/static/index.html` — lightweight browser review workspace.
- `app/demo.py` — creates synthetic PDF files for the walkthrough.

Uploaded file bytes and report contents are processed in memory and are not saved by the app. The audit log stores event metadata, including report ID, actor identifier, event, and decision, but not document content. It is local plaintext and is not an access-controlled or production-grade audit system.

## Technology stack

| Layer | Technologies and role | Repository evidence |
|---|---|---|
| Runtime and API | Python 3.10+; FastAPI application served by Uvicorn, with Starlette as the ASGI layer | `requirements.txt`, `app/main.py` |
| Request validation and uploads | Pydantic (a FastAPI dependency) validates the simulated review request; `python-multipart` supports multipart uploads | `requirements.txt`, `app/main.py` |
| Document processing | PyMuPDF extracts selectable PDF text and page locations; OCR is not included | `requirements.txt`, `app/documents.py` |
| Rules and reports | Python analysis reads a deterministic JSON demonstration rule pack and assembles reports | `app/service.py`, `app/rules.json` |
| Browser interface | Static HTML, CSS, and JavaScript served by FastAPI; no React or frontend build system | `app/static/index.html` |
| Runtime state and audit | Reports live in process memory; audit events append to a local JSONL file with a SHA-256 hash chain; no database is used | `app/main.py`, `app/audit.py` |
| Tests | pytest with httpx for API tests | `requirements-dev.txt` |

`requirements.txt` and `requirements-dev.txt` declare dependency version ranges; this repository does not include a dependency lockfile.

## Features and current boundaries

| Capability | MVP behavior |
|---|---|
| Upload | PDF and PNG/JPEG/TIFF/WebP; up to 10 files, 10 MiB per file |
| PDF extraction | Selectable text; labeled fields with page and bounding-box evidence |
| OCR | Not implemented; images and scanned PDFs without selectable text are marked not assessed |
| Classification | Basic keyword and filename heuristics |
| Rule checks | Versioned consistency and duplicate checks only |
| Handbook compliance | Not implemented; no official source citations or regulatory thresholds are asserted |
| Authenticity | Duplicate checksum, PDF metadata-presence, and QR-like text indicators only; no forgery detection |
| Digital signatures | Verification not implemented |
| Authority verification | Built-in mock synthetic registry only; no real AICTE integration |
| Human decision | Explicit simulated review endpoint; adverse `reject` requires simulated senior approval |
| Audit | Local hash-linked event log; no durable report store or multi-user identity/access control |

Infrastructure evidence is not evaluated as a compliance decision. No floorplan area calculations are performed.

## Setup

Requires Python 3.10+.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the dashboard or [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the API explorer.

The audit log defaults to `data/audit.jsonl` and is ignored by git. Override its location with `AUDITLENS_AUDIT_LOG` if needed. Do not put real personal, institutional, or application data into this prototype.

## Demo

In another terminal, generate three synthetic PDFs:

```powershell
py -m app.demo
```

Upload all files from `demo-data` in the dashboard. The report should flag the deliberate difference between the application and faculty-statement faculty counts, show page-linked evidence, return a match from the mock synthetic registry, and remain pending for officer review. No regulation is asserted by that discrepancy.

To try the adverse-action gate, record a `reject` review without senior approval first (it should be refused); then mark simulated senior approval and submit again. This is a workflow demonstration, not an authorization mechanism.

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Prototype status and mock-adapter label |
| `GET` | `/api/v1/rules` | Read the active demo rule pack |
| `POST` | `/api/v1/analyze` | Multipart `files` upload; returns evidence-linked report |
| `GET` | `/api/v1/reports/{report_id}` | Retrieve a report while the process is running |
| `POST` | `/api/v1/reports/{report_id}/review` | Record `approve`, `reject`, or `request_more_information` with an officer ID |
| `GET` | `/api/v1/audit/verify` | Verify local audit hash chain |

Review request example:

```json
{
  "decision": "approve",
  "officer_id": "SYN-OFFICER-01",
  "senior_approval": false
}
```

Only a `reject` request is currently treated as an adverse action and requires `senior_approval: true`. All review routes are local simulation and do not send decisions to any authority.

## Design decisions

- **Evidence before conclusions:** extracted values include source filename, page, bounding box, and matched text. Rules report comparisons, not compliance verdicts.
- **Deterministic and inspectable:** the small rule pack is versioned JSON, and the same input produces the same comparisons.
- **Honest degradation:** scanned-image text is not extracted without OCR; missing fields are not treated as violations.
- **Mock authority adapter:** synthetic IDs only, no outbound calls, clearly marked in API responses and dashboard.
- **Human decision ownership:** the analysis status is always awaiting review; simulated adverse decisions require a separate senior-approval flag.
- **Minimal data retention:** document bytes and report objects are in memory; audit events intentionally exclude document content.

## Security, safety, and limitations

This is a local prototype, not a production-ready case-management system. Do not upload real applications or identifiable institutional/personnel data. There is no authentication, authorization, CSRF protection, encrypted document store, network deployment hardening, or production secrets management. The audit file is local plaintext and hash chaining is tamper-evident only when the log is retained and independently protected; it is not immutable storage.

The PDF extractor handles selectable text only. It does not perform OCR, robust document layout understanding, QR decoding, digital-signature certificate validation, duplicate detection across cases, malware scanning, or forgery detection. Images and scanned PDFs without selectable text are explicitly marked not assessed. Metadata presence and QR-like text are weak preliminary indicators and do not establish authenticity. Field labels and document classification are heuristic. The built-in synthetic authority record is not an authority connection. Rule pack content is not derived from an official Handbook and contains no regulatory thresholds, legal interpretations, or current-amendment citations. Human officers must verify primary documents, applicable official guidance, and any adverse action; this prototype cannot approve, reject, or determine compliance.

## Roadmap

1. Add a reviewed Handbook rule-ingestion process with official source/page citations, version tracking, effective dates, and explicit handling for uncertain amendments.
2. Add swappable OCR and extraction adapters with evaluation on consented, privacy-safe synthetic data and page/bounding-box evidence.
3. Implement test-CA digital signature verification and QR validation with clear certificate-chain and trust-store boundaries.
4. Add stronger case persistence, encryption-at-rest, access control, protected audit retention, and audit-chain export/verification.
5. Build defect-injected synthetic evaluation sets and report precision/recall by extraction/check type; do not claim model accuracy before evaluation.
6. Design a real authority-verification adapter only after authorized interface, security, and governance requirements are established.

## Tests

```powershell
py -m pytest
```

Tests cover cross-document evidence and mismatch reporting, the mock-only authority boundary, image OCR disclosure, file validation, senior approval for simulated rejection, and audit-chain integrity.
