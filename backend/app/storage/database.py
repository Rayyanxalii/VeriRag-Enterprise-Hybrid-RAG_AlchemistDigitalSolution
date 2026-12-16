"""Connection pool for Postgres (Supabase)."""

from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def open_pool(database_url: str) -> ConnectionPool:
    # The schema creates the vector extension, which must exist before register_vector can run.
    with psycopg.connect(database_url, connect_timeout=15) as connection:
        connection.execute(SCHEMA_FILE.read_text(encoding="utf-8"))

    pool = ConnectionPool(
        database_url,
        min_size=1,
        max_size=5,  # Supabase's free session pooler allows few connections.
        kwargs={"row_factory": dict_row},
        configure=register_vector,
        # Hosted databases drop idle connections, so test each one before using it.
        check=ConnectionPool.check_connection,
        open=False,
    )
    pool.open(wait=True, timeout=30)
    return pool
