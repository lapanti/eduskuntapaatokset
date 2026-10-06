"""CLI entry point."""

from __future__ import annotations

import logging
from pathlib import Path

import click

from eduskuntapaatokset import __version__
from eduskuntapaatokset.api import Client
from eduskuntapaatokset.db import DEFAULT_DB_PATH, connect
from eduskuntapaatokset.members import load_members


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
@click.option("--db", type=click.Path(), default=str(DEFAULT_DB_PATH), show_default=True)
@click.option("--refresh", is_flag=True, help="Re-fetch instead of reading the cache.")
@click.pass_context
def load(ctx: click.Context, db: str, refresh: bool):
    """Fetch a table and store it in SQLite."""
    ctx.obj.update(db=Path(db), refresh=refresh)


@load.command("members")
@click.pass_context
def load_members_cmd(ctx: click.Context):
    """MemberOfParliament → members (+ terms, districts, groups, minister posts)."""
    conn = connect(ctx.obj["db"])
    try:
        with Client(cache_dir=ctx.obj["cache_dir"]) as c:
            stats = load_members(c, conn, refresh=ctx.obj["refresh"])
    finally:
        conn.close()
    click.echo(f"members: {stats['rows']} rows, {stats['distinct']} distinct, "
               f"{stats['errors']} errors → {ctx.obj['db']}")


if __name__ == "__main__":
    main()
