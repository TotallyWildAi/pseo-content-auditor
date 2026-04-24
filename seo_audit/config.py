"""Runtime configuration for seo_audit."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven settings."""

    model_config = SettingsConfigDict(env_prefix="SEO_AUDIT_", env_file=".env", extra="ignore")

    # Crawl
    default_rps: float = 2.0
    default_sample_size: int = 2000
    crawl_concurrency: int = 8
    user_agent: str = "seo-audit/0.1 (+https://github.com/example/seo-audit)"

    # CrUX
    crux_api_key: str | None = None

    # Storage
    artifact_dir: str = "./artifacts"
    cache_dir: str = "./.cache"

    # Severity thresholds
    thin_content_min_words: int = 250
    near_dup_jaccard: float = 0.85
    template_collision_min_pages: int = 10


def get_settings() -> Settings:
    return Settings()
