import uuid

import psycopg
import pytest

from app.db import Database
from app.privacy.audit import AuditLogger
from tests.phase2_support import Harness


def test_audit_logs_are_append_only_except_for_erasure_anonymization(
    phase2: Harness,
) -> None:
    harness = phase2
    actor = uuid.uuid4()
    audit = AuditLogger(Database(harness.database_url))
    audit.record(
        actor_user_id=actor,
        action="CASE_READ",
        resource_type="CASE",
        resource_id=str(uuid.uuid4()),
        metadata={"test": True},
    )

    with psycopg.connect(harness.database_url) as connection:
        row = connection.execute(
            "SELECT id FROM public.audit_logs WHERE actor_user_id = %s "
            "ORDER BY id DESC LIMIT 1",
            (actor,),
        ).fetchone()
    assert row is not None
    audit_id = int(row[0])

    with (
        pytest.raises(psycopg.Error, match="append-only"),
        psycopg.connect(harness.database_url) as connection,
    ):
        connection.execute(
            "UPDATE public.audit_logs SET metadata = %s WHERE id = %s",
            ('{"tampered": true}', audit_id),
        )

    with (
        pytest.raises(psycopg.Error, match="append-only"),
        psycopg.connect(harness.database_url) as connection,
    ):
        connection.execute(
            "DELETE FROM public.audit_logs WHERE id = %s",
            (audit_id,),
        )

    with psycopg.connect(harness.database_url) as connection:
        connection.execute(
            "UPDATE public.audit_logs SET actor_user_id = NULL WHERE id = %s",
            (audit_id,),
        )

    with psycopg.connect(harness.database_url) as connection:
        stored = connection.execute(
            "SELECT actor_user_id, metadata FROM public.audit_logs WHERE id = %s",
            (audit_id,),
        ).fetchone()
    assert stored is not None
    assert stored[0] is None
    assert stored[1] == {"test": True}
