import pytest
from fastapi.testclient import TestClient

from app.core.rate_limit import api_rate_limiter, auth_rate_limiter
from app.main import app


@pytest.fixture(autouse=True)
def reset_rate_limiters():
    auth_rate_limiter.reset()
    api_rate_limiter.reset()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
