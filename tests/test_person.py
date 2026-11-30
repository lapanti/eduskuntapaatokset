"""person: a hand-built database of a few votes, every figure counted by hand below.

Group vihr is MP and 2001–2003 (choices in that order: J Jaa, E Ei, T Tyhjää, P Poissa); kok is
3001–3002. Over MP's votes in vihr (v1–v6, v10; in v7 he sat as non-attached):

    v1  JJEE  2–2 split: a tie for everyone
    v2  EJJJ  3–1: MP deviates
    v3  JJJE  3–1, coded R: 2003 deviates
    v4  JPPP  MP alone present: no line
    v5  TJJP  2–1: MP deviates (Tyhjää against Jaa), labels unknown
    v6  PJJE  MP absent; 2003 deviates
    v10 EJJJ  2023, before --since: MP deviates

v8 is annulled and v9's rows do not add up to its totals; both would be deviations.
"""

import hashlib
import json
from collections import Counter

import pytest
from click.testing import CliRunner

from eduskuntapaatokset.cli import main
from eduskuntapaatokset.db import connect, insert_many, upsert
from eduskuntapaatokset.person import (
    AmbiguousName,
    connect_ro,
    find_members,
    norm_group,
    person_record,
)

MP = 1385
LIIK = 5002  # synthetic member of a small group
R = (MP, 2001, 2002, 2003)
KOK = (3001, 3002)
CHOICE = {"J": "Jaa", "E": "Ei", "T": "Tyhjää", "P": "Poissa"}


def rows(code, pids, choices):
    return [(p, code, CHOICE[c]) for p, c in zip(pids, choices, strict=True)]


def add_member(conn, pid, first, last, groups=(("vihr01", "Vihreä eduskuntaryhmä"),)):
    upsert(conn, "members", {"person_id": pid, "last_name": last, "first_name": first,
                             "birth_year": 1970, "source_url": f"https://x/{pid}",
                             "loaded_at": "t"}, "person_id")
    insert_many(conn, "member_groups", [{"person_id": pid, "code": c, "name": n,
                                         "start_date": "2015-04-22", "end_date": None,
                                         "is_current": 1} for c, n in groups])


def add_vote(conn, vote_id, date, mp_rows, *, annulled=0, counts_match=1,
             labels=("Mietintö", "Hylkäysehdotus")):
    tally = Counter(c for _, _, c in mp_rows)
    upsert(conn, "votes", {
        "vote_id": vote_id, "language": "fi", "session_year": int(date[:4]),
        "session_number": 1, "vote_number": vote_id, "session_date": date,
        "started_at": f"{date} 14:00:00", "annulled": annulled, "title": f"Äänestys {vote_id}",
        "item_title": "Kohta", "matter": f"HE {vote_id}/2024 vp",
        "minutes_url": f"https://www.eduskunta.fi/ptk/{vote_id}",
        "result_url": f"https://www.eduskunta.fi/aanestystulos/{vote_id}",
        "jaa": tally["Jaa"], "ei": tally["Ei"], "tyhjia": tally["Tyhjää"],
        # a mismatched load: the totals count one Poissa more than there are rows
        "poissa": tally["Poissa"] + (not counts_match), "total": len(mp_rows) + (not counts_match),
        "jaa_label": labels[0], "ei_label": labels[1],
        "direction_note": None if labels[0] else "not_in_minutes_or_ambiguous",
        "evidence": f"Ehdotus \"jaa\" ({vote_id})" if labels[0] else None,
        "source_url": "u", "loaded_at": "2026-10-07T00:00:00+00:00"}, "vote_id")
    insert_many(conn, "mp_votes", [{"row_id": vote_id * 100 + i, "vote_id": vote_id,
                                    "person_id": p, "group_code": g, "choice": c}
                                   for i, (p, g, c) in enumerate(mp_rows)])
    upsert(conn, "mp_vote_loads", {
        "vote_id": vote_id, "mp_rows": len(mp_rows), "document_rows": 0, "fetch_attempts": 1,
        "counts_match": counts_match,
        "check_note": None if counts_match else "poissa rows 0 vote 1",
        "loaded_at": "2026-10-07T00:00:00+00:00"}, "vote_id")


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.db"
    conn = connect(path)
    add_member(conn, MP, "Atte", "Harjanne")
    for pid in R[1:]:
        add_member(conn, pid, "X", f"R{pid}")
    for pid in KOK:
        add_member(conn, pid, "X", f"K{pid}", groups=(("kok01", "Kokoomus"),))
    add_member(conn, 4001, "X", "Erk", groups=(("pg60", "Eduskuntaryhmään kuulumaton"),))
    add_vote(conn, 1, "2024-01-10", rows("vihr", R, "JJEE") + rows("kok", KOK, "EE"))
    add_vote(conn, 2, "2024-01-11", rows("vihr", R, "EJJJ") + rows("kok", KOK, "EE"))
    add_vote(conn, 3, "2024-01-12", rows("VIHR", R, "JJJE"))
    add_vote(conn, 4, "2024-01-13", rows("vihr", R, "JPPP"))
    add_vote(conn, 5, "2024-01-14", rows("vihr", R, "TJJP"), labels=(None, None))
    add_vote(conn, 6, "2024-01-15", rows("vihr", R, "PJJE"))
    add_vote(conn, 7, "2024-01-16", [(MP, "erk", "Jaa"), (4001, "erk", "Ei")]
             + rows("vihr", R[1:], "JJJ"))
    add_vote(conn, 8, "2024-01-17", rows("vihr", R, "JEEE"), annulled=1)
    add_vote(conn, 9, "2024-01-18", rows("vihr", R, "JEEE"), counts_match=0)
    add_vote(conn, 10, "2023-12-01", rows("vihr", R, "EJJJ"))
    conn.commit()
    conn.close()
    return path


def record(path, **kw):
    conn = connect_ro(path)
    try:
        return person_record(conn, **kw)
    finally:
        conn.close()


def test_totals_exclude_annulled_and_mismatched_votes(db):
    r = record(db, person_id=MP, min_peer_n=1)
    assert r["member"]["last_name"] == "Harjanne"
    assert r["member"]["groups"][0]["code"] == "vihr01"
    assert r["totals"] == {"votes": 8, "jaa": 4, "ei": 2, "tyhjia": 1, "poissa": 1,
                           "first_vote": "2023-12-01", "last_vote": "2024-01-16"}
    assert r["absence_rate"] == 0.125
    assert r["excluded"] == {"annulled": 1, "counts_mismatch": 1, "duplicate_rows": 0,
                             "unknown_choice": 0}
    assert r["dq"] == [{"kind": "counts_mismatch", "vote_id": 9, "session_date": "2024-01-18",
                        "choice": "Jaa", "check_note": "poissa rows 0 vote 1",
                        "result_url": "https://www.eduskunta.fi/aanestystulos/9",
                        "detail": r["dq"][0]["detail"]}]
    assert {8, 9}.isdisjoint(d["vote_id"] for d in r["deviations"])


def test_party_line_is_the_group_plurality_him_included(db):
    p = record(db, person_id=MP, min_peer_n=1)["party_line"]
    assert {k: p[k] for k in ("group", "group_name", "present", "n", "deviations", "rate",
                              "ties", "no_line", "no_group")} == {
        "group": "vihr", "group_name": "Vihreä eduskuntaryhmä", "present": 7, "n": 4,
        "deviations": 3, "rate": 0.75, "ties": 1, "no_line": 1, "no_group": 1}
    assert p["present"] == p["n"] + p["ties"] + p["no_line"] + p["no_group"]
    # MP 3/4, 2001 0/5, 2002 0/5, 2003 2/4 (v3, v6) over MP's votes in vihr: median of
    # 0, 0, 0.5, 0.75; kok, and the erk MP in v7, are not his group
    assert (p["group_median_rate"], p["group_mps"]) == (0.25, 4)
    assert [g["group"] for g in p["groups"]] == ["vihr"]  # VIHR (v3) and vihr are one group


def test_group_median_drops_mps_below_the_minimum(db):
    p = record(db, person_id=MP, min_peer_n=5)["party_line"]
    assert (p["group_median_rate"], p["group_mps"]) == (0.0, 2)  # only 2001 and 2002 reach 5
    assert (p["n"], p["deviations"]) == (4, 3)  # his own figures do not depend on it


def test_deviations_carry_labels_and_sources(db):
    devs = record(db, person_id=MP, min_peer_n=1)["deviations"]
    assert [(d["vote_id"], d["choice"], d["group_majority"]) for d in devs] == [
        (10, "Ei", "Jaa"), (2, "Ei", "Jaa"), (5, "Tyhjää", "Jaa")]  # in vote order
    v2, v5 = devs[1], devs[2]
    assert v2["group_counts"] == {"jaa": 3, "ei": 1, "tyhjia": 0, "poissa": 0}
    assert (v2["jaa_label"], v2["ei_label"], v2["direction_note"]) == (
        "Mietintö", "Hylkäysehdotus", None)
    assert v2["minutes_url"] == "https://www.eduskunta.fi/ptk/2"
    assert v2["result_url"] == "https://www.eduskunta.fi/aanestystulos/2"
    assert (v2["matter"], v2["title"], v2["session_date"]) == (
        "HE 2/2024 vp", "Äänestys 2", "2024-01-11")
    assert v5["group_counts"] == {"jaa": 2, "ei": 0, "tyhjia": 1, "poissa": 1}
    assert (v5["jaa_label"], v5["direction_note"]) == (None, "not_in_minutes_or_ambiguous")


def test_since_narrows_every_figure(db):
    r = record(db, person_id=MP, since="2024-01-01", min_peer_n=1)
    assert r["totals"]["votes"] == 7 and r["totals"]["ei"] == 1
    p = r["party_line"]
    assert (p["n"], p["deviations"], p["ties"], p["no_line"]) == (3, 2, 1, 1)
    # MP 2/3, 2001 0/4, 2002 0/4, 2003 2/3
    assert p["group_median_rate"] == 0.3333
    assert 10 not in [d["vote_id"] for d in r["deviations"]]
    assert r["_meta"]["query"]["since"] == "2024-01-01"
    assert r["_meta"]["coverage"]["fi_votes"] == 9


def test_two_member_group_ties_or_agrees_and_a_lone_member_has_no_line(tmp_path):
    conn = connect(tmp_path / "t.db")
    add_member(conn, LIIK, "Testi", "Liike", groups=(("liik01", "Liike Nyt"),))
    add_member(conn, 5001, "X", "Y", groups=(("liik01", "Liike Nyt"),))
    add_vote(conn, 1, "2024-01-10", rows("liik", (LIIK, 5001), "JE"))
    add_vote(conn, 2, "2024-01-11", rows("liik", (LIIK, 5001), "EJ"))
    add_vote(conn, 3, "2024-01-12", rows("liik", (LIIK, 5001), "JJ"))
    add_vote(conn, 4, "2024-01-13", rows("liik", (LIIK, 5001), "EP"))
    conn.commit()
    conn.close()
    p = record(tmp_path / "t.db", person_id=LIIK, min_peer_n=1)["party_line"]
    assert (p["present"], p["n"], p["deviations"], p["ties"], p["no_line"]) == (4, 1, 0, 2, 1)
    assert p["group_name"] == "Liike Nyt"


def test_name_resolves_exactly_and_never_picks(db):
    conn = connect(db)
    conn.execute("UPDATE members SET full_first_names = 'Atte Erik' WHERE person_id = ?",
                 (MP,))
    add_member(conn, 7001, "Matti", "Virtanen")
    add_member(conn, 7002, "Matti", "Virtanen")
    conn.commit()
    conn.close()
    conn = connect_ro(db)
    try:
        for name in ("  atte HARJANNE ", "Harjanne Atte",
                     "Atte Erik Harjanne"):
            assert [m["person_id"] for m in find_members(conn, name)] == [MP]
        assert find_members(conn, "Atte Harj") == []
        r = person_record(conn, name="Atte Harjanne")
        assert (r["_meta"]["resolved"]["person_id"], r["_meta"]["resolved"]["matches"]) == (MP, 1)
        assert r["totals"]["votes"] == 8
        with pytest.raises(AmbiguousName) as e:
            person_record(conn, name="matti virtanen")
        assert [c["person_id"] for c in e.value.candidates] == [7001, 7002]
    finally:
        conn.close()


def test_non_member_is_null(db):
    r = record(db, name="Ei Edustaja")
    assert r["member"] is None and r["totals"] is None and r["party_line"] is None
    assert r["deviations"] == [] and r["dq"] == []
    assert (r["_meta"]["resolved"]["person_id"], r["_meta"]["resolved"]["matches"]) == (None, 0)
    assert record(db, person_id=999999)["member"] is None


def test_norm_group_joins_member_groups_to_vote_codes():
    assert norm_group("kok01") == norm_group("kok") == "kok"
    assert norm_group("wr10") == "wr" and norm_group("AT") == "at"
    assert norm_group(None) is None and norm_group("") is None


def cli(*args):
    return CliRunner().invoke(main, ["person", *map(str, args)])


def test_cli_json_leaves_the_database_untouched(db):
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    result = cli("--person-id", MP, "--json", "--db", db)
    assert result.exit_code == 0, result.output
    r = json.loads(result.stdout)
    assert (r["totals"]["jaa"], r["party_line"]["deviations"]) == (4, 3)
    assert r["_meta"]["db"] == str(db.resolve())
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before


def test_cli_non_member_is_null_with_exit_0(db):
    result = cli("--name", "Ei Edustaja", "--json", "--db", db)
    assert result.exit_code == 0, result.output
    r = json.loads(result.stdout)
    assert r["member"] is None and r["totals"] is None and r["deviations"] == []


def test_cli_errors(db, tmp_path):
    missing = tmp_path / "missing.db"
    result = cli("--person-id", MP, "--db", missing)
    assert result.exit_code == 1 and "no database" in result.output
    assert not missing.exists()  # never created
    assert cli("--db", db).exit_code == 2
    assert cli("--person-id", MP, "--name", "Atte Harjanne", "--db", db).exit_code == 2
    conn = connect(db)
    add_member(conn, 7001, "Matti", "Virtanen")
    add_member(conn, 7002, "Matti", "Virtanen")
    conn.commit()
    conn.close()
    result = cli("--name", "Matti Virtanen", "--db", db)
    assert result.exit_code == 2 and "7001" in result.output and "7002" in result.output


def test_cli_text_summary(db):
    result = cli("--person-id", MP, "--since", "2024-01-01", "--db", db)
    assert result.exit_code == 0, result.output
    assert "Jaa 4, Ei 1, Tyhjää 1, Poissa 1; absence 14.3%" in result.output
    assert "2 of 3 against the group majority (66.7%)" in result.output
    assert "counts_mismatch 9: poissa rows 0 vote 1" in result.output
