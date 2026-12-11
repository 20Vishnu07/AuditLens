# AuditLens target architecture

> **Design proposal, not current implementation.** These diagrams show the intended system concept. The repository currently contains a local prototype; see the [README](../README.md) for what is implemented and its limitations.

## System block diagram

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

## Hierarchical review flow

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
