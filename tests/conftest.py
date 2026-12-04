"""Shared pytest fixtures, including session-scoped paths and real-data loaders."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from aegisiq.api.main import app
from aegisiq.core.config import DATA_DIR
from aegisiq.ingestion.loader import build_units, load_users, raw_records


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return DATA_DIR


@pytest.fixture(scope="session")
def xlsx_path(data_dir: Path) -> Path:
    return data_dir / "IIT_Hackathon_Enterprise_Knowledge.xlsx"


@pytest.fixture(scope="session")
def pdf_dir(data_dir: Path) -> Path:
    return data_dir / "pdf"


@pytest.fixture(scope="session")
def raw_data_available(xlsx_path: Path, pdf_dir: Path) -> bool:
    return xlsx_path.exists() and any(pdf_dir.glob("*.pdf"))


@pytest.fixture(scope="session")
def real_dataset(raw_data_available: bool, xlsx_path: Path, pdf_dir: Path):
    """Load users, physical records, and KnowledgeUnits once when hackathon data is present."""
    if not raw_data_available:
        pytest.skip("Real hackathon dataset not present in data/raw/")
    users = load_users(xlsx_path)
    records = list(raw_records(xlsx_path, pdf_dir))
    units = build_units(records)
    return users, records, units


@pytest.fixture(scope="session")
def api_client() -> TestClient:
    return TestClient(app)
