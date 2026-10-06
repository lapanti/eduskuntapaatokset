"""CLI entry point."""

from __future__ import annotations

import logging
from pathlib import Path

import click

from eduskuntapaatokset import __version__
from eduskuntapaatokset.api import Client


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


if __name__ == "__main__":
    main()
