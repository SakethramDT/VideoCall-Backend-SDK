import pytest
from app.core.logging import setup_logging

@pytest.fixture(scope="session", autouse=True)
def setup_test_logging():
    setup_logging()
