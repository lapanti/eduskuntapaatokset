"""CLI entry point."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import click

from eduskuntapaatokset import __version__
from eduskuntapaatokset.api import Client
from eduskuntapaatokset.api_votes import load_api_votes, year_dataset
from eduskuntapaatokset.db import DEFAULT_DB_PATH, connect
from eduskuntapaatokset.eduskunta_api import EduskuntaApi
from eduskuntapaatokset.members import load_members
from eduskuntapaatokset.minutes import load_directions
from eduskuntapaatokset.mp_votes import load_mp_votes, mp_votes_report
from eduskuntapaatokset.person import AmbiguousName, connect_ro, person_record
from eduskuntapaatokset.questions import load_questions, questions_report
from eduskuntapaatokset.reconcile import reconcile
from eduskuntapaatokset.search import DEFAULT_LIMIT, KINDS, UnknownGroup, search
from eduskuntapaatokset.speeches import load_speeches, speeches_report
from eduskuntapaatokset.votes import FIRST_YEAR, load_votes


@click.group()
@click.version_option(__version__)
@click.option("-v", "--verbose", is_flag=True)
@click.option("--cache-dir", type=click.Path(), default="data/cache", show_default=True)
@click.pass_context
def main(ctx: click.Context, verbose: bool, cache_dir: str):
    """Eduskunta roll-call votes and documents into SQLite."""
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    ctx.obj = {"cache_dir": Path(cache_dir)}


@main.command()
@click.pass_context
def tables(ctx: click.Context):
    """List the API's tables."""
    with Client(cache_dir=ctx.obj["cache_dir"]) as c:
        for t in c.tables():
            click.echo(t)


@main.command()
@click.pass_context
def counts(ctx: click.Context):
    """Row counts per table (avoindata `tables/counts`: import deltas, not totals)."""
    with Client(cache_dir=ctx.obj["cache_dir"]) as c:
        for t, n in c.counts().items():
            click.echo(f"{t:28} {n:>8}")


@main.group()
def load():
    """Fetch a table and store it in SQLite."""


def load_options(f):
    """--db and --refresh, shared by every ``load`` subcommand."""
    f = click.option("--refresh", is_flag=True, help="Re-fetch instead of reading the cache.")(f)
    return click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH,
                        show_default=True)(f)


@load.command("members")
@load_options
@click.pass_context
def load_members_cmd(ctx: click.Context, db: Path, refresh: bool):
    """api.eduskunta.fi kansanedustaja → members (+ terms, districts, groups, minister posts)."""
    conn = connect(db)
    try:
        with EduskuntaApi(cache_dir=ctx.obj["cache_dir"]) as api:
            stats = load_members(api, conn, refresh=refresh)
    finally:
        conn.close()
    click.echo(f"members: {stats['stored']} stored of {stats['rows']} rows "
               f"({stats['expected']} expected, {stats['duplicates']} duplicates), "
               f"{stats['errors']} errors → {db}")
    if not stats["complete"]:
        raise click.ClickException("INCOMPLETE (dataset ≠ count): nothing stored")


def year_options(f):
    f = click.option("--to-year", type=int, default=None, help="Default: current year.")(f)
    return click.option("--from-year", type=int, default=FIRST_YEAR, show_default=True)(f)


def echo_stats(name: str, stats: dict, db: Path) -> None:
    incomplete = stats.pop("incomplete", [])
    click.echo(f"{name}: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in stats.items())
               + f" → {db}")
    if incomplete:
        click.echo("INCOMPLETE (dataset ≠ count): " + "; ".join(incomplete))


@load.command("votes")
@load_options
@year_options
@click.pass_context
def load_api_votes_cmd(ctx: click.Context, db: Path, refresh: bool, from_year: int,
                       to_year: int | None):
    """api.eduskunta.fi → votes, mp_votes, vote_tallies (avoindata rows are kept)."""
    conn = connect(db)
    try:
        with EduskuntaApi(cache_dir=ctx.obj["cache_dir"]) as api:
            stats = load_api_votes(api, conn, first_year=from_year, last_year=to_year,
                                   refresh=refresh)
    finally:
        conn.close()
    echo_stats("votes", stats, db)


@load.command("speeches")
@load_options
@year_options
@click.pass_context
def load_speeches_cmd(ctx: click.Context, db: Path, refresh: bool, from_year: int,
                      to_year: int | None):
    """api.eduskunta.fi puheenvuoro → speeches (every plenary speech)."""
    conn = connect(db)
    try:
        with EduskuntaApi(cache_dir=ctx.obj["cache_dir"]) as api:
            stats = load_speeches(api, conn, first_year=from_year, last_year=to_year,
                                  refresh=refresh)
    finally:
        conn.close()
    echo_stats("speeches", stats, db)


@load.command("group-speeches")
@load_options
@year_options
@click.pass_context
def load_group_speeches_cmd(ctx: click.Context, db: Path, refresh: bool, from_year: int,
                            to_year: int | None):
    """api.eduskunta.fi puheenvuoro type R → speeches (view group_speeches) only."""
    conn = connect(db)
    try:
        with EduskuntaApi(cache_dir=ctx.obj["cache_dir"]) as api:
            stats = load_speeches(api, conn, first_year=from_year, last_year=to_year,
                                  type_code="R", refresh=refresh)
    finally:
        conn.close()
    echo_stats("group speeches", stats, db)


@load.command("questions")
@load_options
@year_options
@click.pass_context
def load_questions_cmd(ctx: click.Context, db: Path, refresh: bool, from_year: int,
                       to_year: int | None):
    """api.eduskunta.fi valtiopaivaasia KK → written_questions."""
    conn = connect(db)
    try:
        with EduskuntaApi(cache_dir=ctx.obj["cache_dir"]) as api:
            stats = load_questions(api, conn, first_year=from_year, last_year=to_year,
                                   refresh=refresh)
    finally:
        conn.close()
    echo_stats("questions", stats, db)


@load.command("avoindata-votes")
@load_options
@click.option("--from-year", type=int, default=FIRST_YEAR, show_default=True)
@click.option("--to-year", type=int, default=None, help="Default: current year.")
@click.option("--minutes-id", default=None,
              help='Only this session, e.g. "PTK 125/2024 vp" (instead of the years).')
@click.pass_context
def load_votes_cmd(ctx: click.Context, db: Path, refresh: bool, from_year: int,
                   to_year: int | None, minutes_id: str | None):
    """Old API: SaliDBAanestys → votes. Being emptied (Nov 2026); use `load votes`."""
    conn = connect(db)
    try:
        with Client(cache_dir=ctx.obj["cache_dir"]) as c:
            stats = load_votes(c, conn, first_year=from_year, last_year=to_year,
                               minutes_id=minutes_id, refresh=refresh)
    finally:
        conn.close()
    not_converged = stats.pop("not_converged")
    click.echo("votes: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in stats.items())
               + f" → {db}")
    if not_converged:
        click.echo("not converged (draw cap hit, may be short): " + " ".join(not_converged))


@load.command("directions")
@load_options
@click.option("--minutes-id", "minutes_ids", multiple=True,
              help='Only this session, e.g. "PTK 94/2026 vp". Repeatable.')
@click.pass_context
def load_directions_cmd(ctx: click.Context, db: Path, refresh: bool,
                        minutes_ids: tuple[str, ...]):
    """Session minutes (api.eduskunta.fi asiakirja PTK) → what Jaa and Ei meant per vote."""
    conn = connect(db)
    try:
        with EduskuntaApi(cache_dir=ctx.obj["cache_dir"]) as api:
            stats = load_directions(api, conn, refresh=refresh, minutes_ids=list(minutes_ids))
    finally:
        conn.close()
    click.echo("directions: " + ", ".join(f"{v} {k.replace('_', ' ')}"
                                          for k, v in stats.items()) + f" → {db}")


@load.command("avoindata-mp-votes")
@load_options
@click.option("--vote-id", "vote_ids", type=int, multiple=True,
              help="Load (or reload) only these votes. Repeatable.")
@click.option("--limit", type=int, default=None, help="Stop after N votes.")
@click.pass_context
def load_mp_votes_cmd(ctx: click.Context, db: Path, refresh: bool, vote_ids: tuple[int, ...],
                      limit: int | None):
    """Old API: SaliDBAanestysEdustaja + …Asiakirja → mp_votes, vote_documents. Being emptied."""
    conn = connect(db)
    try:
        with Client(cache_dir=ctx.obj["cache_dir"]) as c:
            stats = load_mp_votes(c, conn, vote_ids=list(vote_ids) or None, limit=limit,
                                  refresh=refresh)
        click.echo(f"mp-votes: {stats['votes']} votes, {stats['mp_rows']} MP rows, "
                   f"{stats['documents']} documents, {stats['refetched']} refetched, "
                   f"{stats['mismatches']} count mismatches, "
                   f"{stats['noted']} noted, {len(stats['failed'])} failed → {db}")
        if stats["failed"]:
            click.echo("failed (rerun to retry): " + " ".join(map(str, stats["failed"])))
        echo_mp_votes_report(conn)
    finally:
        conn.close()


@main.group()
def report():
    """Offline summaries of what is stored; never fetches."""


@report.command("mp-votes")
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH, show_default=True)
def report_mp_votes_cmd(db: Path):
    """Coverage of mp_votes and every anomaly found by the per-vote checks."""
    conn = connect(db)
    try:
        echo_mp_votes_report(conn)
    finally:
        conn.close()


@report.command("reconcile")
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH, show_default=True)
@year_options
@click.option("--json-out", type=click.Path(path_type=Path), default=None,
              help="Write the full result, every listed vote included, to this file.")
@click.pass_context
def report_reconcile_cmd(ctx: click.Context, db: Path, from_year: int, to_year: int | None,
                         json_out: Path | None):
    """avoindata votes in the database vs api.eduskunta.fi (vote datasets from the cache)."""
    conn = connect_ro(db)
    try:
        with EduskuntaApi(cache_dir=ctx.obj["cache_dir"]) as api:
            votes = []
            for y in range(from_year, (to_year or datetime.now(UTC).year) + 1):
                votes += [r["aanestys"] for r in year_dataset(api, y).rows.values()]
        result = reconcile(conn, votes)
    finally:
        conn.close()
    if json_out:
        json_out.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    click.echo(json.dumps({k: v for k, v in result.items() if k != "lists"},
                          ensure_ascii=False, indent=1))
    for k, items in result["lists"].items():
        click.echo(f"\n{k}: {len(items)}")
        for it in items[:15]:
            click.echo(f"  {json.dumps(it, ensure_ascii=False)[:240]}")


@report.command("speeches")
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH, show_default=True)
def report_speeches_cmd(db: Path):
    """Coverage of speeches: by type and year, speakers not in members."""
    conn = connect_ro(db)
    try:
        r = speeches_report(conn)
    finally:
        conn.close()
    click.echo(f"{r['speeches']} speeches, {r['group_speeches']} group speeches, "
               f"{r['speakers']} speakers, {r['no_person']} without person_id, "
               f"{r['no_text']} without text")
    click.echo("by type: " + ", ".join(f"{c} {n} {k}" for c, n, k in r["by_type"]))
    click.echo("by year (all, R): " + ", ".join(f"{y} {n} {g}" for y, n, g in r["by_year"]))
    click.echo(f"speakers not in members: {len(r['speakers_not_in_members'])}")
    for pid, first, last, role, n in r["speakers_not_in_members"][:30]:
        click.echo(f"  {pid}: {first} {last} ({role or '-'}), {n} speeches")


@report.command("questions")
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH, show_default=True)
def report_questions_cmd(db: Path):
    """Coverage of written questions: by year, askers not in members."""
    conn = connect_ro(db)
    try:
        r = questions_report(conn)
    finally:
        conn.close()
    click.echo(f"{r['questions']} questions, {r['askers']} askers, {r['no_person']} without "
               f"person_id, {r['several_first_signers']} with several first signers, "
               f"{r['with_other_signers']} with co-signers (count only)")
    click.echo("by year (all, answered): " + ", ".join(f"{y} {n} {a}" for y, n, a in r["by_year"]))
    click.echo(f"askers not in members: {len(r['askers_not_in_members'])}")
    for pid, first, last, n in r["askers_not_in_members"][:30]:
        click.echo(f"  {pid}: {first} {last}, {n} questions")


def echo_mp_votes_report(conn) -> None:
    r = mp_votes_report(conn)
    click.echo(f"\nloaded {r['loaded']} of {r['fi_votes']} Finnish votes, {r['remaining']} "
               f"remaining ({r['not_finnish']} non-Finnish votes not crawled); "
               f"{r['mp_rows']} MP rows, {r['documents']} documents, "
               f"{r['refetched']} votes needed MP rows refetched, "
               f"{r['no_documents']} votes without documents, "
               f"{r['missing_person_rows']} MP rows without person_id")
    click.echo(f"count mismatches: {len(r['mismatches'])}")
    for m in r["mismatches"]:
        click.echo(f"  {m['vote_id']}: {m['check_note']}  {m['result_url']}")
    click.echo(f"counts match but noted: {len(r['noted'])}")
    for n in r["noted"]:
        click.echo(f"  {n['vote_id']}: {n['check_note']}")
    click.echo(f"person_id not in members: {len(r['unknown_persons'])}")
    for pid, first, last, votes in r["unknown_persons"]:
        click.echo(f"  {pid}: {first} {last} (as given), {votes} votes")


@main.command("person")
@click.option("--person-id", type=int, help="members.person_id (= EdustajaHenkiloNumero).")
@click.option("--name", help='First and last name, either order, e.g. "Etunimi Sukunimi"; '
                             "exact, ignoring case.")
@click.option("--since", type=click.DateTime(formats=["%Y-%m-%d"]),
              help="Only votes on or after this date (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Print the whole record as JSON.")
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH, show_default=True)
def person_cmd(person_id: int | None, name: str | None, since: datetime | None, as_json: bool,
               db: Path):
    """One MP's votes: totals, absence, party line, deviations. Read-only, offline.

    A name or id that matches no one prints `member: null` and exits 0; a name that matches
    several members exits 2 and lists them.
    """
    if (person_id is None) == (name is None):
        raise click.UsageError("give exactly one of --person-id and --name")
    try:
        conn = connect_ro(db)
    except FileNotFoundError as exc:
        raise click.ClickException(str(exc)) from exc
    try:
        record = person_record(conn, person_id=person_id, name=name,
                               since=since.date().isoformat() if since else None,
                               db=str(db.resolve()))
    except AmbiguousName as exc:
        raise click.UsageError(
            f"--name {name!r} matches {len(exc.candidates)} members; pass --person-id: "
            + "; ".join(f"{c['person_id']} {c['first_name']} {c['last_name']} "
                        f"(born {c['birth_year']})" for c in exc.candidates)) from exc
    except sqlite3.Error as exc:
        raise click.ClickException(f"{db}: {exc}") from exc
    finally:
        conn.close()
    if as_json:
        click.echo(json.dumps(record, ensure_ascii=False, indent=2))
    else:
        echo_person(record)


def echo_person(r: dict) -> None:
    def pct(x):
        return "n/a" if x is None else f"{x:.1%}"

    meta, t, p = r["_meta"], r["totals"], r["party_line"]
    if t is None:
        q = meta["query"]
        click.echo(f"no member and no votes for {q['name'] or q['person_id']!r}")
        return
    m = r["member"]
    who = f"{m['first_name']} {m['last_name']}" if m else "not in members"
    click.echo(f"{who}, person_id {meta['resolved']['person_id']}")
    click.echo(f"{t['votes']} votes {t['first_vote']} – {t['last_vote']}: Jaa {t['jaa']}, "
               f"Ei {t['ei']}, Tyhjää {t['tyhjia']}, Poissa {t['poissa']}; "
               f"absence {pct(r['absence_rate'])}")
    click.echo("excluded: " + ", ".join(f"{v} {k.replace('_', ' ')}"
                                        for k, v in r["excluded"].items()))
    click.echo(f"party line ({p['group']}): {p['deviations']} of {p['n']} against the group "
               f"majority ({pct(p['rate'])}); group median {pct(p['group_median_rate'])} over "
               f"{p['group_mps']} MPs; {p['ties']} ties, {p['no_line']} no line, "
               f"{p['no_group']} no group")
    click.echo(f"dq: {len(r['dq'])}")
    for d in r["dq"]:
        click.echo(f"  {d['kind']} {d.get('vote_id', d.get('count', ''))}: "
                   f"{d.get('check_note') or d['detail']}")


@main.command("search")
@click.argument("topics", nargs=-1, metavar="[TOPIC]...")
@click.option("--any", "any_topic", is_flag=True, help="One TOPIC is enough; default: all.")
@click.option("--matter", help='Only this matter, e.g. "HE 50/2026 vp".')
@click.option("--since", type=click.DateTime(formats=["%Y-%m-%d"]), help="From this date on.")
@click.option("--until", type=click.DateTime(formats=["%Y-%m-%d"]), help="Up to this date.")
@click.option("--group", help="Group code, e.g. kok, sd, vihr.")
@click.option("--kind", "kinds", type=click.Choice(KINDS), multiple=True,
              help="Repeatable; default: all three.")
@click.option("--speech-type", type=click.Choice(["E", "T", "V", "N", "R"]),
              help="Only speeches of this type; R = ryhmäpuheenvuoro.")
@click.option("--limit", type=click.IntRange(min=0), default=DEFAULT_LIMIT, show_default=True,
              help="Records listed per kind; the totals count every match.")
@click.option("--full-text", is_flag=True, help="Whole speeches in the JSON, not excerpts.")
@click.option("--json", "as_json", is_flag=True, help="Print the whole result as JSON.")
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH, show_default=True)
def search_cmd(topics: tuple[str, ...], any_topic: bool, matter: str | None,
               since: datetime | None, until: datetime | None, group: str | None,
               kinds: tuple[str, ...], speech_type: str | None, limit: int, full_text: bool,
               as_json: bool, db: Path):
    """Votes, speeches and written questions by topic, matter, date and group. Offline.

    A TOPIC is a substring, so give the stem ("asumistu"); quote a phrase. No match exits 0; an
    unknown group exits 2 and lists the known ones.
    """
    if not (any(t.strip() for t in topics) or matter or since or until or group):
        raise click.UsageError("give a TOPIC, --matter, --since, --until or --group")
    try:
        conn = connect_ro(db)
    except FileNotFoundError as exc:
        raise click.ClickException(str(exc)) from exc
    try:
        result = search(conn, topics, any_topic=any_topic, matter=matter,
                        since=since.date().isoformat() if since else None,
                        until=until.date().isoformat() if until else None, group=group,
                        kinds=tuple(k for k in KINDS if k in kinds) or KINDS,
                        speech_type=speech_type, limit=limit, full_text=full_text,
                        db=str(db.resolve()))
    except UnknownGroup as exc:
        raise click.UsageError(str(exc)) from exc
    except sqlite3.Error as exc:
        raise click.ClickException(f"{db}: {exc}") from exc
    finally:
        conn.close()
    if as_json:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        echo_search(result)


def echo_search(result: dict) -> None:
    for kind, cov in result["_meta"]["coverage"].items():
        r = result[kind]
        click.echo(f"{kind}: {r['total']} matches, {r['returned']} listed "
                   f"(data {cov['first_date']} – {cov['last_date']})")
        if r.get("by_group"):
            click.echo("  by group: " + ", ".join(f"{g['group'] or 'none'} {g['count']}"
                                                  for g in r["by_group"]))
        if r.get("without_group"):
            click.echo(f"  {r['without_group']} more match but carry no group code")
        for it in r["items"]:
            {"votes": echo_vote, "speeches": echo_speech, "questions": echo_question}[kind](it)


def echo_vote(v: dict) -> None:
    flags = [f for f, on in (("ANNULLED", v["annulled"]),
                             ("COUNTS DO NOT MATCH", v["counts_match"] == 0)) if on]
    click.echo(f"  {v['session_date']} {v['matter'] or '-'}: {v['title']}"
               + "".join(f" [{f}]" for f in flags))
    if v["jaa_label"] or v["ei_label"]:
        click.echo(f"    Jaa = {v['jaa_label']}; Ei = {v['ei_label']}")
    else:
        click.echo(f"    direction unknown ({v['direction_note']})")
    click.echo(f"    Jaa {v['jaa']}, Ei {v['ei']}, Tyhjää {v['tyhjia']}, Poissa {v['poissa']}; "
               "per group in that order: " + ", ".join(f"{g or 'none'} {c['jaa']}/{c['ei']}/{c['tyhjia']}/{c['poissa']}"
                           for g, c in v["group_counts"].items()))
    click.echo(f"    {v['result_url']}")


def echo_speech(s: dict) -> None:
    text = " ".join((s.get("excerpt") or s.get("text") or "").split())
    click.echo(f"  {s['session_date']} {s['first_name']} {s['last_name']} "
               f"({s['group'] or s['speaker_role'] or '-'}), {s['type_name'] or 'no type'}, "
               f"{s['matter'] or '-'}\n    {text}\n    {s['source_url']}")


def echo_question(q: dict) -> None:
    click.echo(f"  {q['submitted_date']} {q['question_id']} {q['first_name']} {q['last_name']} "
               f"({q['group'] or '-'}): {q['title']}\n    {q['matter_url'] or q['source_url']}")


if __name__ == "__main__":
    main()
