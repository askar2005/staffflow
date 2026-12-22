from app.core.config import Settings
from app.schemas.common import PaginatedResponse


def test_normalized_database_url_escapes_at_in_password() -> None:
    settings = Settings(
        DATABASE_URL="postgresql+psycopg://postgres:Pass@002@localhost:5432/staffflow_db",
        SECRET_KEY="test-secret-key-with-at-least-32-chars",
    )
    assert (
        settings.normalized_database_url
        == "postgresql+psycopg://postgres:Pass%40002@localhost:5432/staffflow_db"
    )


def test_paginated_response_total_pages() -> None:
    empty = PaginatedResponse.create(items=[], total=0, page=1, page_size=10)
    assert empty.total_pages == 1

    multi = PaginatedResponse.create(items=["a", "b"], total=21, page=1, page_size=10)
    assert multi.total_pages == 3
