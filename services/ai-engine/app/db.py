from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.rows import dict_row


@dataclass(frozen=True)
class Database:
    """Connection factory used by the API services.

    Supabase's session pooler front-loads connection setup, so a short-lived
    connection per operation is deliberate here and keeps transactions explicit.
    """

    dsn: str

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection[Any]]:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            yield connection
