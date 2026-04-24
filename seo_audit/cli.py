"""Typer CLI entrypoint."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .config import get_settings
from .models import SEVERITY_ORDER
from .pipeline import run_audit
from .report import save_report

app = typer.Typer(help="Audit programmatic-SEO sites for quality issues.", no_args_is_help=True)
console = Console()


@app.command()
def run(
    sitemap: str = typer.Option(..., "--sitemap", help="Sitemap URL to audit."),
    sample: int = typer.Option(2000, "--sample", help="Sample size."),
    rps: float = typer.Option(2.0, "--rps", help="Requests per second per host."),
    out: Path = typer.Option(Path("./artifacts"), "--out", help="Output artifact directory."),
    fail_on: str = typer.Option(
        "critical",
        "--fail-on",
        help="Exit non-zero if any finding >= this severity. One of: critical, high, medium, low, never.",
    ),
) -> None:
    """Run an audit end-to-end."""
    settings = get_settings()
    report = run_audit(sitemap, sample_size=sample, rps=rps, settings=settings)
    json_path, md_path = save_report(report, out)

    table = Table(title=f"Audit {report.audit_id}")
    table.add_column("Severity")
    table.add_column("Count", justify="right")
    for sev in ("critical", "high", "medium", "low"):
        table.add_row(sev, str(report.summary_counts.get(sev, 0)))
    console.print(table)
    console.print(f"[green]JSON:[/green] {json_path}")
    console.print(f"[green]Markdown:[/green] {md_path}")

    if fail_on != "never":
        threshold = {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(fail_on, 0)
        for f in report.findings:
            if SEVERITY_ORDER[f.severity] <= threshold:
                raise typer.Exit(code=1)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8000, "--port"),
) -> None:
    """Start the FastAPI service."""
    import uvicorn  # noqa: F401  # optional at runtime

    from .api import create_app

    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    app()
