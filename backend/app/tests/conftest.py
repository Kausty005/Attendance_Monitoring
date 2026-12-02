import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated test environment before importing app
_tmp_dir = Path(tempfile.mkdtemp(prefix="attendai_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir / 'test.db'}"
os.environ["STORAGE_ROOT"] = str(_tmp_dir / "storage")
os.environ["CELERY_EAGER"] = "true"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest"

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def teacher_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "teacher@attendai.edu",
            "password": "Teacher@12345",
        },
    )
    assert res.status_code == 200
    return res.json()["access_token"]
