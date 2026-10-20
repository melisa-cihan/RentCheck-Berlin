"""Typed application settings loaded from ``config.yaml`` and the environment."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config.yaml"


class HttpSettings(BaseModel):
    """Politeness and transport settings for all outgoing HTTP requests."""

    user_agent: str
    timeout_s: float
    min_delay_s: float
    max_delay_s: float


class PathSettings(BaseModel):
    """Data directory layout, relative to the project root."""

    raw: Path
    interim: Path
    processed: Path
    reference: Path
    historic: Path

    def resolve(self, name: str) -> Path:
        """Return the absolute path of a configured data directory."""
        relative: Path = getattr(self, name)
        return PROJECT_ROOT / relative


class MietspiegelSettings(BaseModel):
    """Which Mietspiegel edition the engine uses."""

    edition: int


class LegalThresholds(BaseModel):
    """Ratios of asking rent to local comparative rent that define severity classes."""

    mietpreisbremse: float
    mietpreisueberhoehung: float
    mietwucher: float
    new_build_cutoff: str


class CollectorSettings(BaseModel):
    """Scheduling, storage and monitoring of the long-running collector."""

    db_path: Path
    status_path: Path
    backup_dir: Path
    backup_keep: int
    backup_every_hours: float
    cycle_minutes: float
    full_sweep_hours: float
    incremental_max_pages: int
    full_sweep_max_pages: int
    details_per_cycle: int
    alert_no_new_hours: float
    portals: list[str]

    def resolve(self, name: str) -> Path:
        """Absolute path of a configured file or directory."""
        path: Path = getattr(self, name)
        return path if path.is_absolute() else PROJECT_ROOT / path


class HistoricSource(BaseModel):
    """URL prefixes to enumerate for one portal and a substring every capture must contain."""

    must_contain: str
    prefixes: list[str]


class HistoricSettings(BaseModel):
    """Wayback Machine backfill of historic listings."""

    db_path: Path
    batch_size: int
    pause_minutes: float
    min_delay_s: float
    max_delay_s: float
    sources: dict[str, HistoricSource]

    def resolve_db(self) -> Path:
        """Absolute path of the historic database."""
        return self.db_path if self.db_path.is_absolute() else PROJECT_ROOT / self.db_path


class Secrets(BaseSettings):
    """Values that come from the environment / ``.env`` only."""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    mietcheck_contact_email: str = ""
    anthropic_api_key: str = ""


class Settings(BaseModel):
    """Root settings object."""

    data_source: Literal["dummy", "real"]
    http: HttpSettings
    paths: PathSettings
    mietspiegel: MietspiegelSettings
    legal_thresholds: LegalThresholds
    collector: CollectorSettings
    historic: HistoricSettings

    @property
    def user_agent(self) -> str:
        """User-Agent including the contact address when one is configured."""
        contact = Secrets().mietcheck_contact_email
        return f"{self.http.user_agent} contact:{contact}" if contact else self.http.user_agent


DATA_DIR_ENV = "MIETCHECK_DATA_{}"  # e.g. MIETCHECK_DATA_PROCESSED=/backup/processed


@lru_cache(maxsize=1)
def get_settings(path: Path = CONFIG_PATH) -> Settings:
    """Load and validate the YAML configuration once per process.

    Data directories can be overridden per environment variable (``MIETCHECK_DATA_RAW``,
    ``..._INTERIM``, ``..._PROCESSED``, ...), so the cluster app reads the cluster's volumes.
    """
    with path.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    for name in PathSettings.model_fields:
        override = os.environ.get(DATA_DIR_ENV.format(name.upper()))
        if override:
            raw["paths"][name] = override
    return Settings.model_validate(raw)
