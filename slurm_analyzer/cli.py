"""CLI interface using Click."""

from __future__ import annotations

import json
import sys
from typing import Optional

import click
from rich.console import Console

from slurm_analyzer import __version__


def _get_data(demo: bool):
    from slurm_analyzer.collector import collect_demo, collect_live

    if demo:
        return collect_demo()
    return collect_live()


@click.group(invoke_without_command=True)
@click.option("--demo", is_flag=True, help="Use sample data (no Slurm required)")
@click.option("--json", "as_json", is_flag=True, help="Output raw data as JSON")
@click.option("--no-color", is_flag=True, help="Disable colors")
@click.option("-p", "--partition", default=None, help="Filter to a specific partition")
@click.version_option(version=__version__)
@click.pass_context
def main(ctx: click.Context, demo: bool, as_json: bool, no_color: bool, partition: Optional[str]) -> None:
    """Analyze Slurm cluster resources — GPUs, CPUs, memory, and optimal allocation commands."""
    ctx.ensure_object(dict)
    ctx.obj["demo"] = demo
    ctx.obj["as_json"] = as_json
    ctx.obj["no_color"] = no_color
    ctx.obj["partition"] = partition

    if ctx.invoked_subcommand is not None:
        return

    # Default: show overview
    console = Console(no_color=no_color, stderr=False)
    try:
        data = _get_data(demo)
    except RuntimeError as e:
        console.print(f"[red]Error:[/] {e}")
        console.print("[dim]Tip: use --demo to see sample output without Slurm[/]")
        sys.exit(1)

    if as_json:
        _print_json(data, partition)
        return

    from slurm_analyzer.display import show_overview

    show_overview(console, data)


@main.command()
@click.pass_context
def gpus(ctx: click.Context) -> None:
    """Detailed GPU node status and allocation commands."""
    console = Console(no_color=ctx.obj["no_color"], stderr=False)
    try:
        data = _get_data(ctx.obj["demo"])
    except RuntimeError as e:
        console.print(f"[red]Error:[/] {e}")
        sys.exit(1)

    if ctx.obj["as_json"]:
        _print_json(data, ctx.obj["partition"])
        return

    from slurm_analyzer.display import show_gpus

    show_gpus(console, data)


@main.command()
@click.pass_context
def mpi(ctx: click.Context) -> None:
    """Multi-node / MPI allocation recommendations."""
    console = Console(no_color=ctx.obj["no_color"], stderr=False)
    try:
        data = _get_data(ctx.obj["demo"])
    except RuntimeError as e:
        console.print(f"[red]Error:[/] {e}")
        sys.exit(1)

    if ctx.obj["as_json"]:
        _print_json(data, ctx.obj["partition"])
        return

    from slurm_analyzer.display import show_mpi

    show_mpi(console, data)


@main.command()
@click.pass_context
def nodes(ctx: click.Context) -> None:
    """Show per-node resource details."""
    console = Console(no_color=ctx.obj["no_color"], stderr=False)
    try:
        data = _get_data(ctx.obj["demo"])
    except RuntimeError as e:
        console.print(f"[red]Error:[/] {e}")
        sys.exit(1)

    if ctx.obj["as_json"]:
        _print_json(data, ctx.obj["partition"])
        return

    from slurm_analyzer.display import show_nodes

    show_nodes(console, data, partition=ctx.obj["partition"])


def _print_json(data, partition: Optional[str] = None) -> None:
    """Dump cluster data as JSON."""
    nodes = list(data.nodes.values())
    if partition:
        nodes = [n for n in nodes if partition in n.partitions]

    out = {
        "partitions": {
            name: {
                "avail": p.avail,
                "timelimit": p.timelimit,
                "nodes_by_state": p.nodes_by_state,
            }
            for name, p in data.partitions.items()
        },
        "nodes": {
            n.name: {
                "state": n.state,
                "partitions": n.partitions,
                "cpu_total": n.cpu_total,
                "cpu_free": n.cpu_free,
                "cpu_load": n.cpu_load,
                "memory_total_gb": round(n.real_memory_gb, 1),
                "memory_free_gb": round(n.avail_memory_gb, 1),
                "gpus_total": n.total_gpus,
                "gpus_free": n.free_gpus,
                "gpu_type": n.gpu_type,
            }
            for n in nodes
        },
    }
    click.echo(json.dumps(out, indent=2))
