"""CLI entry point."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

import click

from eduskuntapaatokset import __version__
from eduskuntapaatokset.api import Client
from eduskuntapaatokset.db import DEFAULT_DB_PATH, connect
from eduskuntapaatokset.members import load_members
from eduskuntapaatokset.minutes import load_directions
from eduskuntapaatokset.mp_votes import load_mp_votes, mp_votes_report
from eduskuntapaatokset.person import AmbiguousName, connect_ro, person_record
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
    """Row counts per table (import deltas, not totals — see docs/handoff-2026-10.md)."""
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
    """MemberOfParliament → members (+ terms, districts, groups, minister posts)."""
    conn = connect(db)
    try:
        with Client(cache_dir=ctx.obj["cache_dir"]) as c:
            stats = load_members(c, conn, refresh=refresh)
    finally:
        conn.close()
    click.echo(f"members: {stats['rows']} rows, {stats['distinct']} distinct, "
               f"{stats['errors']} errors, {stats['draws']} draws, {stats['conflicts']} conflicts"
               f"{'' if stats['converged'] else ', NOT converged (draw cap hit)'} → {db}")


@load.command("votes")
@load_options
@click.option("--from-year", type=int, default=FIRST_YEAR, show_default=True)
@click.option("--to-year", type=int, default=None, help="Default: current year.")
@click.option("--minutes-id", default=None,
              help='Only this session, e.g. "PTK 125/2024 vp" (instead of the years).')
@click.pass_context
def load_votes_cmd(ctx: click.Context, db: Path, refresh: bool, from_year: int,
                   to_year: int | None, minutes_id: str | None):
    """SaliDBAanestys → votes (one row per roll-call vote, Finnish where available)."""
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
@click.pass_context
def load_directions_cmd(ctx: click.Context, db: Path, refresh: bool):
    """Session minutes → what Jaa and Ei meant per vote (run after `load votes`)."""
    conn = connect(db)
    try:
        with Client(cache_dir=ctx.obj["cache_dir"]) as c:
            stats = load_directions(c, conn, refresh=refresh)
    finally:
        conn.close()
    click.echo("directions: " + ", ".join(f"{v} {k.replace('_', ' ')}"
                                          for k, v in stats.items()) + f" → {db}")


@load.command("mp-votes")
@load_options
@click.option("--vote-id", "vote_ids", type=int, multiple=True,
              help="Load (or reload) only these votes. Repeatable.")
@click.option("--limit", type=int, default=None, help="Stop after N votes.")
@click.pass_context
def load_mp_votes_cmd(ctx: click.Context, db: Path, refresh: bool, vote_ids: tuple[int, ...],
                      limit: int | None):
    """SaliDBAanestysEdustaja + SaliDBAanestysAsiakirja → mp_votes, vote_documents (resumable)."""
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
@click.option("--name", help='First and last name, either order, e.g. "Anders Adlercreutz"; '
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


if __name__ == "__main__":
    main()
