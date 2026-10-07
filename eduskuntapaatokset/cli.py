"""CLI entry point."""

from __future__ import annotations

import logging
from pathlib import Path

import click

from eduskuntapaatokset import __version__
from eduskuntapaatokset.api import Client
from eduskuntapaatokset.db import DEFAULT_DB_PATH, connect
from eduskuntapaatokset.members import load_members
from eduskuntapaatokset.minutes import load_directions
from eduskuntapaatokset.mp_votes import load_mp_votes, mp_votes_report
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
               f"{stats['errors']} errors → {db}")


@load.command("votes")
@load_options
@click.option("--from-year", type=int, default=FIRST_YEAR, show_default=True)
@click.option("--to-year", type=int, default=None, help="Default: current year.")
@click.pass_context
def load_votes_cmd(ctx: click.Context, db: Path, refresh: bool, from_year: int,
                   to_year: int | None):
    """SaliDBAanestys → votes (one row per roll-call vote, Finnish where available)."""
    conn = connect(db)
    try:
        with Client(cache_dir=ctx.obj["cache_dir"]) as c:
            stats = load_votes(c, conn, first_year=from_year, last_year=to_year, refresh=refresh)
    finally:
        conn.close()
    click.echo("votes: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in stats.items())
               + f" → {db}")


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


if __name__ == "__main__":
    main()
