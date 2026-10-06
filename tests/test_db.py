from eduskuntapaatokset.db import connect, insert_many, upsert


def test_connect_creates_schema_and_upserts(tmp_path):
    conn = connect(tmp_path / "sub" / "t.db")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"members", "member_terms", "member_districts", "member_groups",
            "member_minister_posts"} <= tables
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1

    row = {"person_id": 1, "last_name": "A", "source_url": "u", "loaded_at": "t"}
    upsert(conn, "members", row, "person_id")
    upsert(conn, "members", {**row, "last_name": "B"}, "person_id")
    assert [tuple(r) for r in conn.execute("SELECT last_name FROM members")] == [("B",)]

    insert_many(conn, "member_terms", [{"person_id": 1, "start_date": "2019", "end_date": None}])
    conn.execute("DELETE FROM members")
    assert conn.execute("SELECT count(*) FROM member_terms").fetchone()[0] == 0  # cascade

    # reconnect is idempotent
    conn.close()
    connect(tmp_path / "sub" / "t.db").close()
