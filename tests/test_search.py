"""search: a hand-built database of three votes, four speeches and two questions."""

import hashlib
import json

import pytest
from click.testing import CliRunner
from test_person import KOK, R, add_vote, rows

from eduskuntapaatokset.cli import main
from eduskuntapaatokset.db import connect, upsert
from eduskuntapaatokset.person import connect_ro
from eduskuntapaatokset.search import EXCERPT_CHARS, UnknownGroup, excerpt, search, topic_pattern

LONG = "Alku. " + "x" * 400 + " ÄLYKÄS\nliikenne " + "y" * 400


def add_speech(conn, n, date, group, text, *, type_code="T", matter="HE 1/2024 vp", role=None):
    upsert(conn, "speeches", {
        "speech_id": f"PUH {n}", "session_date": date, "started_at": f"{date}T12:00:0{n}Z",
        "item_title": "Kohta", "matter": matter, "matter_title": "Laki teistä",
        "type_code": type_code, "type_name": "Puhe", "person_id": n, "first_name": "X",
        "last_name": f"S{n}", "speaker_role": role, "speaker_group": group, "text": text,
        "source_url": f"https://x/puh/{n}", "loaded_at": "t"}, "speech_id")


def add_question(conn, n, date, group, title):
    upsert(conn, "written_questions", {
        "question_id": f"KK {n}/2024 vp", "year": 2024, "number": n, "title": title,
        "submitted_date": date, "person_id": n, "first_name": "X", "last_name": f"Q{n}",
        "group_code": group, "first_signers": 1, "source_url": f"https://x/kk/{n}",
        "loaded_at": "t"}, "question_id")


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.db"
    conn = connect(path)
    add_vote(conn, 1, "2024-01-10", rows("vihr", R, "JJEP") + rows("KOK", KOK, "EE"))
    add_vote(conn, 2, "2024-02-10", rows("vihr", R, "JJJJ"), labels=(None, None))
    add_vote(conn, 3, "2024-03-10", rows("kok", KOK, "JT"), counts_match=0)
    conn.execute("UPDATE votes SET item_title = 'Laki ÄLYLIIKENTEESTÄ' WHERE vote_id IN (1, 3)")
    add_speech(conn, 1, "2024-01-10", "vihr\xa0", LONG)
    add_speech(conn, 2, "2024-01-10", " kok", "Tie on pitkä.", type_code="R")
    add_speech(conn, 3, "2024-02-10", None, "Älykäs liikenne maksaa.", role="ministeri")
    add_speech(conn, 4, "2024-03-10", "kok", None, matter="HE 10/2024 vp")
    add_question(conn, 1, "2024-01-15", "vihr", "Kirjallinen kysymys älyliikenteestä")
    add_question(conn, 2, "2024-02-15", "kok", "Kirjallinen kysymys teistä")
    conn.commit()
    conn.close()
    return path


def run(path, *topics, **kw):
    conn = connect_ro(path)
    try:
        return search(conn, topics, **kw)
    finally:
        conn.close()


def ids(result, kind):
    key = {"votes": "vote_id", "speeches": "speech_id", "questions": "question_id"}[kind]
    return [it[key] for it in result[kind]["items"]]


def test_topic_folds_finnish_letters_and_whitespace(db):
    r = run(db, "älyliiken")
    assert ids(r, "votes") == [3, 1]  # newest first
    assert r["votes"]["items"][0]["matched_in"] == ["item_title"]
    assert ids(r, "questions") == ["KK 1/2024 vp"]
    assert ids(run(db, "älykäs liikenne"), "speeches") == ["PUH 3", "PUH 1"]


def test_all_topics_by_default_one_with_any(db):
    assert ids(run(db, "älykäs", "maksaa"), "speeches") == ["PUH 3"]
    assert ids(run(db, "maksaa", "pitkä", any_topic=True), "speeches") == ["PUH 3", "PUH 2"]


def test_topics_are_literal(db):
    assert run(db, "laki.*teistä")["speeches"]["total"] == 0


def test_votes_carry_labels_sources_and_raw_group_counts(db):
    v = run(db, matter="HE 1/2024")["votes"]["items"][0]
    assert v["group_counts"] == {"kok": {"jaa": 0, "ei": 2, "tyhjia": 0, "poissa": 0},
                                 "vihr": {"jaa": 2, "ei": 1, "tyhjia": 0, "poissa": 1}}
    assert (v["jaa_label"], v["ei_label"]) == ("Mietintö", "Hylkäysehdotus")
    assert v["evidence"] and v["minutes_url"] and v["result_url"]
    unknown = run(db, matter="HE 2/2024 vp")["votes"]["items"][0]
    assert (unknown["jaa_label"], unknown["direction_note"]) == (
        None, "not_in_minutes_or_ambiguous")
    bad = run(db, matter="HE 3/2024 vp")["votes"]["items"][0]
    assert (bad["counts_match"], bad["check_note"]) == (0, "poissa rows 0 vote 1")


def test_vote_without_mp_rows_has_no_group_counts(db):
    conn = connect(db)
    conn.execute("DELETE FROM mp_votes WHERE vote_id = 2")
    conn.execute("DELETE FROM mp_vote_loads WHERE vote_id = 2")
    conn.commit()
    conn.close()
    v = run(db, matter="HE 2/2024 vp")["votes"]["items"][0]
    assert (v["group_counts"], v["counts_match"]) == ({}, None)


def test_matter_is_exact(db):
    r = run(db, matter=" he 1/2024 ")
    assert ids(r, "votes") == [1]
    assert "PUH 4" not in ids(r, "speeches")  # HE 10/2024
    assert ids(run(db, matter="KK 2/2024 vp"), "questions") == ["KK 2/2024 vp"]


def test_group_ignores_case_spacing_and_digits(db):
    r = run(db, group="KOK01")
    assert ids(r, "votes") == [3, 1]
    assert r["votes"]["items"][1]["group_counts"] == {
        "kok": {"jaa": 0, "ei": 2, "tyhjia": 0, "poissa": 0}}
    assert ids(r, "speeches") == ["PUH 4", "PUH 2"]
    assert ids(r, "questions") == ["KK 2/2024 vp"]


def test_group_reports_matches_without_a_group(db):
    r = run(db, "älykäs", group="vihr")["speeches"]
    assert (r["total"], r["without_group"]) == (1, 1)
    assert run(db, "älykäs")["speeches"]["by_group"] == [{"group": None, "count": 1},
                                                         {"group": "vihr", "count": 1}]


def test_unknown_group_lists_the_known(db):
    with pytest.raises(UnknownGroup) as e:
        run(db, group="vihreät")
    assert e.value.known == ["kok", "vihr"]


def test_dates_are_inclusive(db):
    r = run(db, since="2024-01-10", until="2024-02-10")
    assert ids(r, "votes") == [2, 1]
    assert ids(r, "questions") == ["KK 1/2024 vp"]


def test_limit_cuts_the_list_not_the_totals(db):
    r = run(db, since="2024-01-01", limit=1)
    assert [(r[k]["total"], r[k]["returned"], len(r[k]["items"]))
            for k in ("votes", "speeches", "questions")] == [(3, 1, 1), (4, 1, 1), (2, 1, 1)]
    assert sum(g["count"] for g in r["speeches"]["by_group"]) == 4


def test_kinds_speech_type_and_coverage(db):
    r = run(db, matter="HE 1/2024", kinds=("speeches",), speech_type="R")
    assert ids(r, "speeches") == ["PUH 2"] and "votes" not in r
    assert r["_meta"]["coverage"] == {"speeches": {
        "rows": 4, "first_date": "2024-01-10", "last_date": "2024-03-10", "loaded_at": "t"}}


def test_speech_excerpt_or_full_text(db):
    s = run(db, "älykäs liikenne")["speeches"]["items"][1]
    assert "ÄLYKÄS\nliikenne" in s["excerpt"] and "text" not in s
    assert s["excerpt"].startswith("…") and s["excerpt"].endswith("…")
    assert s["text_chars"] == len(LONG)
    assert run(db, "älykäs", full_text=True)["speeches"]["items"][1]["text"] == LONG


def test_excerpt_edges():
    assert excerpt(None, []) is None
    assert excerpt("lyhyt", []) == "lyhyt"
    assert excerpt("a" * 1000, []) == "a" * 2 * EXCERPT_CHARS + "…"
    assert excerpt("sana loppu", [topic_pattern("sana")]) == "sana loppu"


def cli(*args):
    return CliRunner().invoke(main, ["search", *map(str, args)])


def test_cli_json_leaves_the_database_untouched(db):
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    result = cli("älyliiken", "--kind", "votes", "--until", "2024-01-31", "--json", "--db", db)
    assert result.exit_code == 0, result.output
    r = json.loads(result.stdout)
    assert ids(r, "votes") == [1] and r["_meta"]["query"]["until"] == "2024-01-31"
    assert r["_meta"]["caller_must"]
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before


def test_cli_text(db):
    out = cli("--since", "2024-01-01", "--db", db).output
    assert "votes: 3 matches, 3 listed (data 2024-01-10 – 2024-03-10)" in out
    assert "Jaa = Mietintö; Ei = Hylkäysehdotus" in out
    assert "direction unknown (not_in_minutes_or_ambiguous)" in out
    assert "[COUNTS DO NOT MATCH]" in out and "vihr 2/1/0/1" in out
    assert "(ministeri)" in out and "KK 2/2024 vp X Q2 (kok)" in out
    assert "1 more match but carry no group code" in cli("--group", "kok", "--db", db).output


def test_cli_errors(db, tmp_path):
    assert cli("--db", db).exit_code == 2
    assert cli(" ", "--db", db).exit_code == 2
    result = cli("--group", "xyz", "--db", db)
    assert result.exit_code == 2 and "known: kok, vihr" in result.output
    missing = tmp_path / "missing.db"
    result = cli("tie", "--db", missing)
    assert result.exit_code == 1 and not missing.exists()
    nothing = cli("olematon", "--db", db)
    assert nothing.exit_code == 0 and "votes: 0 matches" in nothing.output
