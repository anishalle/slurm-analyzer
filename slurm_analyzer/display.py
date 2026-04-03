"""Rich-based terminal display for cluster analysis."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from rich.columns import Columns
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from slurm_analyzer.collector import ClusterData
from slurm_analyzer.parser import NodeInfo, PartitionInfo

# ── Helpers ──────────────────────────────────────────────────────────────────

STATE_COLORS = {
    "idle": "green",
    "mix": "yellow",
    "mixed": "yellow",
    "alloc": "red",
    "allocated": "red",
    "drain": "bright_black",
    "drained": "bright_black",
    "draining": "bright_black",
    "down": "bright_black",
    "resv": "cyan",
    "reserved": "cyan",
}


def _state_style(state: str) -> str:
    return STATE_COLORS.get(state.lower().rstrip("*~#$"), "white")


def _fmt_mem(mb: float) -> str:
    gb = mb / 1024
    if gb >= 1024:
        return f"{gb / 1024:.1f}T"
    if gb >= 1:
        return f"{gb:.0f}G"
    return f"{mb:.0f}M"


def _bar(used: float, total: float, width: int = 20) -> Text:
    if total == 0:
        return Text("░" * width, style="bright_black")
    ratio = min(used / total, 1.0)
    filled = round(ratio * width)
    if ratio < 0.5:
        color = "green"
    elif ratio < 0.8:
        color = "yellow"
    else:
        color = "red"
    bar = Text()
    bar.append("█" * filled, style=color)
    bar.append("░" * (width - filled), style="bright_black")
    return bar


def _pct(used: float, total: float) -> str:
    if total == 0:
        return "  0%"
    return f"{used / total * 100:3.0f}%"


# ── Overview ─────────────────────────────────────────────────────────────────

def show_overview(console: Console, data: ClusterData) -> None:
    """Main overview screen — the default view."""
    _show_header(console)
    _show_cluster_summary(console, data)
    _show_partition_table(console, data)
    _show_gpu_summary(console, data)
    _show_max_allocatable(console, data)


def _show_header(console: Console) -> None:
    title = Text("SLURM CLUSTER ANALYZER", style="bold bright_white")
    console.print(Panel(title, style="blue", expand=False))
    console.print()


def _show_cluster_summary(console: Console, data: ClusterData) -> None:
    """Top-level cluster numbers."""
    all_nodes = list(data.nodes.values())
    total = len(all_nodes)
    if total == 0:
        console.print("[yellow]No node data available.[/]")
        return

    # Count by state
    state_counts: Dict[str, int] = {}
    for n in all_nodes:
        s = n.base_state.lower()
        # Normalize
        if s in ("mixed",):
            s = "mix"
        elif s in ("allocated",):
            s = "alloc"
        elif s in ("drained", "draining"):
            s = "drain"
        elif s in ("reserved",):
            s = "resv"
        state_counts[s] = state_counts.get(s, 0) + 1

    total_cpus = sum(n.cpu_total for n in all_nodes)
    alloc_cpus = sum(n.cpu_alloc for n in all_nodes)
    total_mem = sum(n.real_memory_mb for n in all_nodes)
    alloc_mem = sum(n.alloc_memory_mb for n in all_nodes)
    total_gpus = sum(n.total_gpus for n in all_nodes)
    alloc_gpus = sum(n.alloc_gpus for n in all_nodes)

    grid = Table.grid(padding=(0, 3))
    grid.add_column(justify="left")
    grid.add_column(justify="left")
    grid.add_column(justify="left")

    # Row 1: Node states
    state_parts = Text()
    for s in ["idle", "mix", "alloc", "drain", "resv", "down"]:
        count = state_counts.get(s, 0)
        if count > 0:
            state_parts.append(f"  {s.upper()} ", style=f"bold {_state_style(s)}")
            state_parts.append(f"{count}")
    node_line = Text(f"Nodes: {total}  ", style="bold")
    node_line.append_text(state_parts)

    grid.add_row(node_line, Text(""), Text(""))

    # Row 2: Resource bars
    cpu_bar = Text("CPUs  ")
    cpu_bar.append_text(_bar(alloc_cpus, total_cpus))
    cpu_bar.append(f"  {alloc_cpus}/{total_cpus} ({_pct(alloc_cpus, total_cpus)})")

    mem_bar = Text("Mem   ")
    mem_bar.append_text(_bar(alloc_mem, total_mem))
    mem_bar.append(f"  {_fmt_mem(alloc_mem)}/{_fmt_mem(total_mem)} ({_pct(alloc_mem, total_mem)})")

    grid.add_row(cpu_bar, mem_bar, Text(""))

    if total_gpus > 0:
        gpu_bar = Text("GPUs  ")
        gpu_bar.append_text(_bar(alloc_gpus, total_gpus))
        gpu_bar.append(f"  {alloc_gpus}/{total_gpus} ({_pct(alloc_gpus, total_gpus)})")
        grid.add_row(gpu_bar, Text(""), Text(""))

    console.print(Panel(grid, title="[bold]Cluster Overview[/]", border_style="blue"))
    console.print()


def _show_partition_table(console: Console, data: ClusterData) -> None:
    """Partition summary table."""
    table = Table(
        title="Partitions",
        show_header=True,
        header_style="bold cyan",
        border_style="bright_black",
        show_lines=False,
        pad_edge=True,
    )
    table.add_column("Partition", style="bold")
    table.add_column("Avail", justify="center")
    table.add_column("Timelimit", justify="center")
    table.add_column("Nodes", justify="right")
    table.add_column("Idle", justify="right", style="green")
    table.add_column("Mix", justify="right", style="yellow")
    table.add_column("Alloc", justify="right", style="red")
    table.add_column("Other", justify="right", style="bright_black")
    table.add_column("GPUs", justify="center")

    for pname, pinfo in sorted(data.partitions.items()):
        idle = len(pinfo.nodes_by_state.get("idle", []))
        mix = len(pinfo.nodes_by_state.get("mix", []))
        alloc = len(pinfo.nodes_by_state.get("alloc", []))
        other = sum(
            len(v)
            for k, v in pinfo.nodes_by_state.items()
            if k not in ("idle", "mix", "alloc")
        )
        total = idle + mix + alloc + other

        # Check if any nodes in this partition have GPUs
        has_gpus = False
        gpu_types: Dict[str, int] = {}
        for nlist in pinfo.nodes_by_state.values():
            for nname in nlist:
                node = data.nodes.get(nname)
                if node and node.total_gpus > 0:
                    has_gpus = True
                    t = node.gpu_type
                    gpu_types[t] = gpu_types.get(t, 0) + node.total_gpus

        gpu_str = ""
        if has_gpus:
            parts = [f"{v}x {k}" for k, v in gpu_types.items()]
            gpu_str = ", ".join(parts)

        avail_style = "green" if pinfo.avail == "up" else "red"
        table.add_row(
            pname,
            Text(pinfo.avail, style=avail_style),
            pinfo.timelimit,
            str(total),
            str(idle) if idle else "-",
            str(mix) if mix else "-",
            str(alloc) if alloc else "-",
            str(other) if other else "-",
            gpu_str or "-",
        )

    console.print(table)
    console.print()


def _show_gpu_summary(console: Console, data: ClusterData) -> None:
    """GPU availability summary."""
    gpu_nodes = [n for n in data.nodes.values() if n.is_gpu_node]
    if not gpu_nodes:
        return

    table = Table(
        title="GPU Availability",
        show_header=True,
        header_style="bold magenta",
        border_style="bright_black",
    )
    table.add_column("GPU Type", style="bold")
    table.add_column("Partition")
    table.add_column("Total", justify="right")
    table.add_column("Free", justify="right", style="green")
    table.add_column("Used", justify="right", style="red")
    table.add_column("Utilization", justify="left")

    # Group by GPU type + partition
    gpu_groups: Dict[Tuple[str, str], Dict] = {}
    for node in gpu_nodes:
        for gres in node.gres:
            partition = node.partitions[0] if node.partitions else "unknown"
            key = (gres.gpu_type, partition)
            if key not in gpu_groups:
                gpu_groups[key] = {"total": 0, "alloc": 0, "nodes": []}
            gpu_groups[key]["total"] += gres.count
            gpu_groups[key]["nodes"].append(node.name)

        for gres_a in node.gres_alloc:
            partition = node.partitions[0] if node.partitions else "unknown"
            # Match to existing group
            for key in gpu_groups:
                if key[1] == partition and (
                    key[0] == gres_a.gpu_type or gres_a.gpu_type in key[0]
                ):
                    gpu_groups[key]["alloc"] += gres_a.count
                    break

    for (gpu_type, partition), info in sorted(gpu_groups.items()):
        total = info["total"]
        alloc = info["alloc"]
        free = total - alloc
        table.add_row(
            gpu_type,
            partition,
            str(total),
            str(free),
            str(alloc),
            _bar(alloc, total, width=15),
        )

    console.print(table)
    console.print()


def _show_max_allocatable(console: Console, data: ClusterData) -> None:
    """Show max resources a user can request, with ready-to-use commands."""
    all_nodes = list(data.nodes.values())
    if not all_nodes:
        return

    # Find best available configs for single-node allocation
    # Consider only idle and mixed nodes
    available = [
        n for n in all_nodes if n.base_state.lower() in ("idle", "mixed", "mix")
    ]
    if not available:
        console.print(
            Panel(
                "[yellow]No idle or mixed nodes available for allocation.[/]",
                title="[bold]Max Allocatable Resources[/]",
                border_style="yellow",
            )
        )
        return

    table = Table(
        title="Max Allocatable (Single Node)",
        show_header=True,
        header_style="bold green",
        border_style="bright_black",
    )
    table.add_column("Category", style="bold")
    table.add_column("Partition")
    table.add_column("Node")
    table.add_column("CPUs", justify="right")
    table.add_column("Memory", justify="right")
    table.add_column("GPUs", justify="right")
    table.add_column("Command", style="dim")

    # Max CPU — pure CPU nodes only (no GPUs), sorted by free CPUs
    cpu_only = sorted(
        [n for n in available if not n.is_gpu_node and "vdi" not in n.partitions],
        key=lambda n: n.cpu_free,
        reverse=True,
    )
    best_cpu: Optional[NodeInfo] = cpu_only[0] if cpu_only else None
    if best_cpu:
        partition = best_cpu.partitions[0] if best_cpu.partitions else "normal"
        mem_gb = int(best_cpu.avail_memory_gb)
        cmd = f"srun -p {partition} -N 1 -c {best_cpu.cpu_free} --mem={mem_gb}G --pty bash"
        table.add_row(
            "Max CPU",
            partition,
            best_cpu.name,
            str(best_cpu.cpu_free),
            f"{mem_gb}G",
            "-",
            cmd,
        )

    # Max GPU — node with the most free GPUs, CPUs scaled proportionally
    gpu_avail = [n for n in available if n.free_gpus > 0]
    if gpu_avail:
        best_gpu = sorted(gpu_avail, key=lambda n: n.free_gpus, reverse=True)[0]
        partition = best_gpu.partitions[0] if best_gpu.partitions else "normal"
        mem_gb = int(best_gpu.avail_memory_gb)
        cpus_per_gpu = best_gpu.cpu_total // best_gpu.total_gpus if best_gpu.total_gpus else best_gpu.cpu_free
        suggested_cpus = min(cpus_per_gpu * best_gpu.free_gpus, best_gpu.cpu_free)
        cmd = (
            f"srun -p {partition} -N 1 -c {suggested_cpus} "
            f"--mem={mem_gb}G --gpus={best_gpu.free_gpus} --pty bash"
        )
        table.add_row(
            "Max GPU",
            partition,
            best_gpu.name,
            str(suggested_cpus),
            f"{mem_gb}G",
            f"{best_gpu.free_gpus}x {best_gpu.gpu_type}",
            cmd,
        )

    # Max Memory — CPU-only nodes first; show only if different from best_cpu
    mem_cpu_only = sorted(cpu_only, key=lambda n: n.avail_memory_gb, reverse=True)
    best_mem: Optional[NodeInfo] = mem_cpu_only[0] if mem_cpu_only else None
    if best_mem and best_mem != best_cpu:
        partition = best_mem.partitions[0] if best_mem.partitions else "normal"
        mem_gb = int(best_mem.avail_memory_gb)
        cmd = f"srun -p {partition} -N 1 -c {best_mem.cpu_free} --mem={mem_gb}G --pty bash"
        table.add_row(
            "Max Memory",
            partition,
            best_mem.name,
            str(best_mem.cpu_free),
            f"{mem_gb}G",
            "-",
            cmd,
        )

    console.print(table)
    console.print()


# ── GPU Detail View ──────────────────────────────────────────────────────────

def show_gpus(console: Console, data: ClusterData) -> None:
    """Detailed GPU view — per-node GPU status."""
    _show_header(console)
    gpu_nodes = [n for n in data.nodes.values() if n.is_gpu_node]
    if not gpu_nodes:
        console.print("[yellow]No GPU nodes found in the cluster.[/]")
        return

    table = Table(
        title="GPU Nodes — Detailed",
        show_header=True,
        header_style="bold magenta",
        border_style="bright_black",
    )
    table.add_column("Node", style="bold")
    table.add_column("State")
    table.add_column("Partition")
    table.add_column("GPU Type")
    table.add_column("GPUs Free/Total", justify="center")
    table.add_column("CPUs Free/Total", justify="center")
    table.add_column("Mem Free/Total", justify="center")
    table.add_column("", justify="left")  # bar

    for node in sorted(gpu_nodes, key=lambda n: (n.partitions[0] if n.partitions else "", n.name)):
        state_text = Text(node.base_state, style=_state_style(node.base_state))
        partition = node.partitions[0] if node.partitions else ""
        gpu_str = f"{node.free_gpus}/{node.total_gpus}"
        cpu_str = f"{node.cpu_free}/{node.cpu_total}"
        mem_str = f"{_fmt_mem(node.real_memory_mb - node.alloc_memory_mb)}/{_fmt_mem(node.real_memory_mb)}"

        table.add_row(
            node.name,
            state_text,
            partition,
            node.gpu_type,
            gpu_str,
            cpu_str,
            mem_str,
            _bar(node.alloc_gpus, node.total_gpus, width=10),
        )

    console.print(table)
    console.print()

    # Quick allocation commands for available GPU nodes
    available_gpu = [n for n in gpu_nodes if n.free_gpus > 0 and n.base_state.lower() in ("idle", "mixed", "mix")]
    if available_gpu:
        console.print("[bold]Quick Allocation Commands:[/]")
        console.print()
        for node in sorted(available_gpu, key=lambda n: n.free_gpus, reverse=True)[:5]:
            partition = node.partitions[0] if node.partitions else "normal"
            if node.total_gpus > 0:
                cpus_per_gpu = node.cpu_total // node.total_gpus
                cpus = min(cpus_per_gpu * node.free_gpus, node.cpu_free)
            else:
                cpus = node.cpu_free
            mem = int(node.avail_memory_gb)
            cmd = f"srun -p {partition} -N 1 -c {cpus} --mem={mem}G --gpus={node.free_gpus} --pty bash"
            console.print(f"  [dim]#[/] {node.name} — {node.free_gpus}x {node.gpu_type}")
            console.print(f"  [green]{cmd}[/]")
            console.print()


# ── MPI / Multi-Node View ───────────────────────────────────────────────────

def show_mpi(console: Console, data: ClusterData) -> None:
    """Multi-node / MPI allocation recommendations."""
    _show_header(console)

    available = [
        n
        for n in data.nodes.values()
        if n.base_state.lower() in ("idle", "mixed", "mix")
    ]

    if not available:
        console.print("[yellow]No nodes available for multi-node allocation.[/]")
        return

    # Group by partition
    by_partition: Dict[str, List[NodeInfo]] = {}
    for node in available:
        for p in node.partitions:
            by_partition.setdefault(p, []).append(node)

    table = Table(
        title="Multi-Node / MPI Availability",
        show_header=True,
        header_style="bold cyan",
        border_style="bright_black",
    )
    table.add_column("Partition", style="bold")
    table.add_column("Available Nodes", justify="right")
    table.add_column("Idle Nodes", justify="right", style="green")
    table.add_column("Min CPUs/Node", justify="right")
    table.add_column("Max Uniform Nodes", justify="right")
    table.add_column("Total CPUs (uniform)", justify="right")
    table.add_column("Total Mem (uniform)", justify="right")
    table.add_column("Total GPUs", justify="right")

    for partition, nodes in sorted(by_partition.items()):
        idle_nodes = [n for n in nodes if n.base_state.lower() == "idle"]
        # For MPI, we want uniform allocation — find the min free resources
        # across idle nodes for guaranteed uniform allocation
        if idle_nodes:
            uniform_set = idle_nodes
        else:
            uniform_set = nodes

        if not uniform_set:
            continue

        min_cpus = min(n.cpu_free for n in uniform_set)
        min_mem = min(n.avail_memory_gb for n in uniform_set)
        total_gpus = sum(n.free_gpus for n in uniform_set)
        n_uniform = len(uniform_set)

        table.add_row(
            partition,
            str(len(nodes)),
            str(len(idle_nodes)),
            str(min_cpus),
            str(n_uniform),
            str(min_cpus * n_uniform),
            f"{int(min_mem * n_uniform)}G",
            str(total_gpus) if total_gpus > 0 else "-",
        )

    console.print(table)
    console.print()

    # Generate example MPI commands for top partitions
    console.print("[bold]Example Multi-Node Commands:[/]")
    console.print()

    for partition, nodes in sorted(by_partition.items(), key=lambda kv: len(kv[1]), reverse=True)[:3]:
        idle_nodes = [n for n in nodes if n.base_state.lower() == "idle"]
        target = idle_nodes if idle_nodes else nodes
        if len(target) < 2:
            continue

        min_cpus = min(n.cpu_free for n in target)
        min_mem = int(min(n.avail_memory_gb for n in target))
        n_nodes = min(len(target), 4)  # Suggest up to 4 nodes
        total_gpus_per_node = min((n.free_gpus for n in target), default=0)

        console.print(f"  [bold]{partition}[/] — {len(target)} nodes available, using {n_nodes}:")

        # CPU-only MPI
        cmd = (
            f"srun -p {partition} -N {n_nodes} --ntasks-per-node=1 "
            f"-c {min_cpus} --mem={min_mem}G ./my_mpi_program"
        )
        console.print(f"  [dim]CPU MPI:[/]  [green]{cmd}[/]")

        # If GPUs available
        if total_gpus_per_node > 0:
            cmd_gpu = (
                f"srun -p {partition} -N {n_nodes} --ntasks-per-node=1 "
                f"-c {min_cpus} --mem={min_mem}G --gpus-per-node={total_gpus_per_node} ./my_mpi_program"
            )
            console.print(f"  [dim]GPU MPI:[/]  [green]{cmd_gpu}[/]")

        # sbatch version
        console.print(f"  [dim]sbatch:[/]   [green]sbatch -p {partition} -N {n_nodes} -c {min_cpus} --mem={min_mem}G job.sh[/]")
        console.print()

    # Tips
    console.print(
        Panel(
            "[bold]MPI Tips:[/]\n"
            "  - Use [cyan]--ntasks-per-node[/] to control processes per node\n"
            "  - Use [cyan]-c / --cpus-per-task[/] for threads per process (e.g. OpenMP + MPI hybrid)\n"
            "  - Use [cyan]--gpus-per-node[/] for distributed GPU training\n"
            "  - For PyTorch DDP: set [cyan]--ntasks-per-node={ngpus}[/] and [cyan]--gpus-per-task=1[/]\n"
            "  - For Horovod: use [cyan]srun --mpi=pmix[/] for best compatibility\n"
            "  - Memory is allocated [bold]per node[/], not per task",
            title="[bold blue]Tips[/]",
            border_style="blue",
        )
    )


# ── Nodes View ───────────────────────────────────────────────────────────────

def show_nodes(console: Console, data: ClusterData, partition: Optional[str] = None) -> None:
    """Show all nodes with resource details."""
    _show_header(console)

    nodes = list(data.nodes.values())
    if partition:
        nodes = [n for n in nodes if partition in n.partitions]

    if not nodes:
        console.print(f"[yellow]No nodes found{f' in partition {partition}' if partition else ''}.[/]")
        return

    table = Table(
        title=f"Node Details{f' — {partition}' if partition else ''}",
        show_header=True,
        header_style="bold cyan",
        border_style="bright_black",
    )
    table.add_column("Node", style="bold")
    table.add_column("State")
    table.add_column("Partition")
    table.add_column("CPUs", justify="center")
    table.add_column("CPU Load", justify="right")
    table.add_column("Memory", justify="center")
    table.add_column("GPUs", justify="center")
    table.add_column("CPU %", justify="left")
    table.add_column("Mem %", justify="left")

    for node in sorted(nodes, key=lambda n: n.name):
        state_text = Text(node.base_state, style=_state_style(node.base_state))
        parts = ", ".join(node.partitions) if node.partitions else "-"
        cpu_str = f"{node.cpu_free}/{node.cpu_total}"
        load_str = f"{node.cpu_load:.1f}" if node.cpu_load > 0 else "-"
        mem_str = f"{_fmt_mem(node.real_memory_mb - node.alloc_memory_mb)}/{_fmt_mem(node.real_memory_mb)}"

        gpu_str = "-"
        if node.total_gpus > 0:
            gpu_str = f"{node.free_gpus}/{node.total_gpus} {node.gpu_type}"

        table.add_row(
            node.name,
            state_text,
            parts,
            cpu_str,
            load_str,
            mem_str,
            gpu_str,
            _bar(node.cpu_alloc, node.cpu_total, width=10),
            _bar(node.alloc_memory_mb, node.real_memory_mb, width=10),
        )

    console.print(table)
