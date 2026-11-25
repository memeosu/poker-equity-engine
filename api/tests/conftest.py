from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from pokerapi.main import create_app
from pokerapi.settings import Settings


def make_client(**overrides) -> TestClient:
    base = dict(rate_limit_per_min=0, allowed_origins=["http://localhost:3000"])
    base.update(overrides)
    return TestClient(create_app(Settings(**base)))


@pytest.fixture()
def client() -> TestClient:
    with make_client() as c:
        yield c
