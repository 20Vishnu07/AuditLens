import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.audit import AuditIntegrityError, AuditLog
from app.documents import MAX_DOCUMENT_BYTES, process_upload
from app.service import analyze_documents, load_rule_pack


MAX_DOCUMENTS = 10
DASHBOARD = Path(__file__).with_name("static") / "index.html"


class ReviewRequest(BaseModel):
    decision: Literal["approve", "reject", "request_more_information"]
    officer_id: str = Field(min_length=1, max_length=80)
    senior_approval: bool = False


def create_app(audit_log_path: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="AuditLens",
        description=(
            "Prototype document review support with synthetic data. "
            "This service does not make regulatory decisions or contact AICTE."
        ),
        version="0.1.0",
    )
    app.state.reports = {}
    app.state.audit_log = AuditLog(
        audit_log_path
        or Path(os.environ.get("AUDITLENS_AUDIT_LOG", "data/audit.jsonl"))
    )

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(DASHBOARD)

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "prototype", "authority_adapter": "mock"}

    @app.get("/api/v1/rules")
    def rules():
        return load_rule_pack()

    @app.post("/api/v1/analyze")
    async def analyze(files: list[UploadFile] = File(...)):
        if not files:
            raise HTTPException(status_code=422, detail="Upload at least one PDF or image.")
        if len(files) > MAX_DOCUMENTS:
            raise HTTPException(
                status_code=413,
                detail=f"A maximum of {MAX_DOCUMENTS} documents can be analyzed at once.",
            )
        documents = []
        for upload in files:
            content = await upload.read(MAX_DOCUMENT_BYTES + 1)
            try:
                documents.append(
                    process_upload(
                        filename=upload.filename or "",
                        media_type=upload.content_type or "application/octet-stream",
                        content=content,
                    )
                )
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error
            finally:
                await upload.close()

        report = analyze_documents(documents)
        try:
            app.state.audit_log.append(
                event="analysis_created",
                report_id=report["report_id"],
                actor="system",
            )
        except AuditIntegrityError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        app.state.reports[report["report_id"]] = report
        return report

    @app.get("/api/v1/reports/{report_id}")
    def get_report(report_id: str):
        report = app.state.reports.get(report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found in this process.")
        return report

    @app.post("/api/v1/reports/{report_id}/review")
    def review_report(report_id: str, request: ReviewRequest):
        report = app.state.reports.get(report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found in this process.")
        if report["human_review"]["status"] != "pending":
            raise HTTPException(status_code=409, detail="This report already has a review decision.")
        if request.decision == "reject" and not request.senior_approval:
            raise HTTPException(
                status_code=422,
                detail="A simulated adverse decision requires senior_approval=true.",
            )
        try:
            app.state.audit_log.append(
                event="human_review_recorded",
                report_id=report_id,
                actor=request.officer_id,
                decision=request.decision,
            )
        except AuditIntegrityError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

        report["status"] = "human_review_recorded"
        report["human_review"] = {
            "status": "recorded",
            "decision": request.decision,
            "officer_id": request.officer_id,
            "senior_approval": request.senior_approval,
        }
        return report

    @app.get("/api/v1/audit/verify")
    def verify_audit_chain():
        try:
            return app.state.audit_log.verify()
        except AuditIntegrityError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    return app


app = create_app()
