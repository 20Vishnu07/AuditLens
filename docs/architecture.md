# AuditLens architecture diagrams

These diagrams distinguish the runnable prototype from the broader project concept. See the [README](../README.md) for the technology stack, setup instructions, and feature boundaries.

## Implemented MVP architecture

```mermaid
flowchart LR
    browser["Static dashboard<br/>app/static/index.html"] -->|"Analyze or review request"| api["FastAPI routes<br/>app/main.py"]
    client["API client"] --> api
    api --> processor["Upload processing<br/>app/documents.py + PyMuPDF"]
    processor --> service["Deterministic analysis<br/>app/service.py"]
    rules[("Demo rules<br/>app/rules.json")] --> service
    registry[("Built-in synthetic registry")] --> service
    service --> report["Evidence-linked report<br/>awaiting human review"]
    report --> memory[("app.state.reports<br/>process memory")]
    memory -->|"Report response"| browser
    api -->|"Analysis and review events"| audit["AuditLog<br/>app/audit.py"]
    audit --> log[("Local JSONL file<br/>SHA-256 hash chain")]
```

The API reads uploaded files into memory, extracts selectable PDF text (images and textless scans are not OCR-processed), compares labeled fields, checks repeated file hashes, and performs a lookup against the built-in synthetic registry. It returns an evidence-linked report and retains that report only in process memory. Analysis and simulated review events are appended to the local audit log; the log does not store document content. The simulated review endpoint records a human decision, with a separate senior-approval flag required for `reject`.

The diagram reflects the current code paths in `app/main.py`, `app/documents.py`, `app/service.py`, `app/rules.json`, `app/audit.py`, and `app/static/index.html`. There is no database, authenticated account system, OCR engine, or live AICTE integration in this implementation.

## Proposed target architecture

> **Design proposal, not current implementation.** The following diagrams show the intended broader system concept, not features available in this repository.

### Target system block diagram

```mermaid
flowchart LR
    applicant["Institution applicant"] --> portal["Submission portal"]
    portal --> identity["Hierarchical identity and access"]
    identity --> api["Application API"]
    api --> schema["Request and document schema validation"]
    schema --> files[("Application and document store")]
    files --> extract["Document extraction<br/>PDF text and OCR"]
    extract --> evidence["Normalized fields and source evidence"]

    handbook[("Versioned AICTE Handbook rules<br/>source references and effective versions")] --> engine["Rule evaluation"]
    evidence --> engine
    engine --> findings["Findings<br/>rule reference, evidence, suggested correction"]
    findings --> queue["Officer review queue"]
    queue --> officer["Review officer<br/>comments and follow-up"]
    officer -->|escalate or hand off| senior["Senior officer<br/>review and comments"]
    officer --> record["Human decision record"]
    senior --> record
    api --> audit[("Protected audit history")]
    record --> audit
```

The rule catalog and rule-evaluation flow are intended to be explainable: a finding should point to the source rule and supporting document evidence, while any suggested correction remains guidance for a human reviewer. Pydantic can validate API payloads and structured data; it is not itself the regulatory rule engine.

### Target hierarchical review flow

```mermaid
flowchart TD
    submit["Applicant submits an application and supporting documents"] --> extract["Extract fields and preserve document evidence"]
    extract --> evaluate["Evaluate against the selected, versioned Handbook rules"]
    evaluate --> report["Prepare findings with source rule, evidence, and suggested correction"]
    report --> review["Review officer examines findings and adds comments"]
    review -->|more information needed| return["Return request for clarification"]
    return --> submit
    review -->|handoff or escalation| senior["Senior officer reviews the case and comments"]
    review -->|complete within role permissions| decision["Record human review outcome"]
    senior -->|additional review required| review
    senior -->|complete within role permissions| decision
    decision --> audit[("Record review history")]
```

This is an illustrative target workflow, not a defined authorization policy. Role permissions, escalation criteria, applicable Handbook editions, and correction text require review and approval by the responsible project and regulatory stakeholders before implementation. The current repository has no authenticated officer accounts, hierarchy, comment support, or Handbook-derived rules.
