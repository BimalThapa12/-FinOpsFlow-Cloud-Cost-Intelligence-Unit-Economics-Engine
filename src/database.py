import duckdb
from contextlib import contextmanager

from src.config import DATABASE_PATH


@contextmanager
def get_connection(read_only=True):

    if read_only and not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    if not read_only:
        DATABASE_PATH.parent.mkdir(
            parents=True,
            exist_ok=True
        )

    conn = duckdb.connect(
        str(DATABASE_PATH),
        read_only=read_only
    )

    try:
        yield conn

    finally:
        conn.close()