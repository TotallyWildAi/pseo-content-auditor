"""JSON + Markdown report rendering."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import AuditReport, Finding

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        autoescape=select_autoescape(disabled_extensions=("j2", "md")),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render_executive_summary(report: AuditReport, top_n: int = 20) -> str:
    grouped: dict[str, list[Finding]] = defaultdict(list)
    for f in report.findings:
        grouped[f.severity.value].append(f)
    env = _env()
    template = env.get_template("executive_summary.md.j2")
    return template.render(report=report, grouped=grouped, top_n=top_n)


def render_json(report: AuditReport) -> str:
    return json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=False)


def save_report(report: AuditReport, out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir) / report.audit_id
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "report.json"
    md_path = out / "executive_summary.md"
    json_path.write_text(render_json(report), encoding="utf-8")
    md_path.write_text(render_executive_summary(report), encoding="utf-8")
    return json_path, md_path
