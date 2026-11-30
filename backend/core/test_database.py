import pytest
from django.db import connection


@pytest.mark.django_db
def test_pgvector_extension_is_enabled():
    with connection.cursor() as cursor:
        cursor.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        row = cursor.fetchone()
    assert row is not None, "pgvector extension is not installed"


@pytest.mark.django_db
def test_vector_distance_query_works():
    with connection.cursor() as cursor:
        cursor.execute("SELECT '[1,0,0]'::vector <=> '[0,1,0]'::vector")
        (distance,) = cursor.fetchone()
    assert distance == pytest.approx(1.0)
