"""FastAPI routes.

This starter runs audits in-process via BackgroundTasks. The ARQ + Redis upgrade
swaps the `_run_audit_bg` call for an `arq.enqueue_job` — the HTTP surface stays
stable.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from ..config import get_settings
from ..models import AuditRequest
from ..pipeline import run_audit
from ..report import save_report

router = APIRouter()

# In-memory job registry — fine for a single-tenant starter.
_JOBS: dict[str, dict] = {}


def _run_audit_bg(job_id: str, req: AuditRequest) -> None:
    settings = get_settings()
    if req.crux_api_key:
        settings.crux_api_key = req.crux_api_key
    try:
        report = run_audit(
            req.sitemap_url,
            sample_size=req.sample_size,
            rps=req.rps,
            settings=settings,
        )
        json_path, md_path = save_report(report, settings.artifact_dir)
        _JOBS[job_id].update(
            {
                "status": "completed",
                "audit_id": report.audit_id,
                "report_json": str(json_path),
                "report_md": str(md_path),
                "summary": report.summary_counts,
            }
        )
    except Exception as e:  # noqa: BLE001
        _JOBS[job_id].update({"status": "failed", "error": str(e)})


@router.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@router.post("/audits", status_code=202)
def create_audit(req: AuditRequest, tasks: BackgroundTasks) -> JSONResponse:
    job_id = uuid.uuid4().hex[:12]
    _JOBS[job_id] = {"status": "queued"}
    tasks.add_task(_run_audit_bg, job_id, req)
    return JSONResponse({"job_id": job_id, "status": "queued"}, status_code=202)


@router.get("/audits/{job_id}")
def get_audit(job_id: str) -> dict:
    if job_id not in _JOBS:
        raise HTTPException(status_code=404, detail="unknown job_id")
    return {"job_id": job_id, **_JOBS[job_id]}


@router.get("/audits/{job_id}/report.json")
def get_report_json(job_id: str) -> FileResponse:
    job = _JOBS.get(job_id)
    if not job or job.get("status") != "completed":
        raise HTTPException(status_code=404, detail="report not ready")
    path = Path(job["report_json"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="report file missing")
    return FileResponse(path, media_type="application/json")


@router.get("/audits/{job_id}/executive_summary.md")
def get_report_md(job_id: str) -> FileResponse:
    job = _JOBS.get(job_id)
    if not job or job.get("status") != "completed":
        raise HTTPException(status_code=404, detail="report not ready")
    path = Path(job["report_md"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="report file missing")
    return FileResponse(path, media_type="text/markdown")
