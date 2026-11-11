import pytest

from app.main import create_app
from app.platform.settings import Settings


@pytest.fixture
def app():
    return create_app(Settings(app_env="test", database_url=Settings().test_database_url))
