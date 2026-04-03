"""Parsers for sinfo and scontrol output."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class PartitionInfo:
    name: str
    avail: str
    timelimit: str
    nodes_by_state: Dict[str, List[str]] = field(default_factory=dict)

    @property
    def total_nodes(self) -> int:
        return sum(len(v) for v in self.nodes_by_state.items())

    @property
    def all_nodes(self) -> List[str]:
        nodes: List[str] = []
        for node_list in self.nodes_by_state.values():
            nodes.extend(node_list)
        return nodes


@dataclass
class GresInfo:
    name: str
    gpu_type: str
    count: int


@dataclass
class NodeInfo:
    name: str
    arch: str = ""
    cores_per_socket: int = 0
    cpu_alloc: int = 0
    cpu_total: int = 0
    cpu_load: float = 0.0
    real_memory_mb: int = 0
    alloc_memory_mb: int = 0
    free_memory_mb: int = 0
    sockets: int = 0
    threads_per_core: int = 1
    state: str = ""
    partitions: List[str] = field(default_factory=list)
    gres: List[GresInfo] = field(default_factory=list)
    gres_alloc: List[GresInfo] = field(default_factory=list)
    cfg_tres: str = ""
    alloc_tres: str = ""

    @property
    def cpu_free(self) -> int:
        return self.cpu_total - self.cpu_alloc

    @property
    def real_memory_gb(self) -> float:
        return self.real_memory_mb / 1024

    @property
    def alloc_memory_gb(self) -> float:
        return self.alloc_memory_mb / 1024

    @property
    def free_memory_gb(self) -> float:
        return self.free_memory_mb / 1024

    @property
    def avail_memory_gb(self) -> float:
        return (self.real_memory_mb - self.alloc_memory_mb) / 1024

    @property
    def total_gpus(self) -> int:
        return sum(g.count for g in self.gres)

    @property
    def alloc_gpus(self) -> int:
        return sum(g.count for g in self.gres_alloc)

    @property
    def free_gpus(self) -> int:
        return self.total_gpus - self.alloc_gpus

    @property
    def gpu_type(self) -> str:
        if self.gres:
            return self.gres[0].gpu_type
        return ""

    @property
    def is_gpu_node(self) -> bool:
        return self.total_gpus > 0

    @property
    def base_state(self) -> str:
        """Normalized state without suffixes like * or ~."""
        s = self.state.rstrip("*~#$")
        return s.upper()


def expand_nodelist(nodelist: str) -> List[str]:
    """Expand a Slurm nodelist like 'c-01-[04-06,11],c-02-[01-03]' into individual node names."""
    nodes: List[str] = []
    i = 0
    while i < len(nodelist):
        # Find the prefix up to a '['
        bracket_start = nodelist.find("[", i)
        comma_pos = nodelist.find(",", i)

        if bracket_start == -1 or (comma_pos != -1 and comma_pos < bracket_start):
            # No bracket or comma comes before bracket — single node
            if comma_pos == -1:
                node = nodelist[i:].strip()
                if node:
                    nodes.append(node)
                break
            else:
                node = nodelist[i:comma_pos].strip()
                if node:
                    nodes.append(node)
                i = comma_pos + 1
                continue

        prefix = nodelist[i:bracket_start]
        bracket_end = nodelist.find("]", bracket_start)
        if bracket_end == -1:
            nodes.append(nodelist[i:].strip())
            break

        range_str = nodelist[bracket_start + 1 : bracket_end]
        for part in range_str.split(","):
            part = part.strip()
            if "-" in part:
                start_s, end_s = part.split("-", 1)
                width = len(start_s)
                for num in range(int(start_s), int(end_s) + 1):
                    nodes.append(f"{prefix}{str(num).zfill(width)}")
            else:
                nodes.append(f"{prefix}{part}")

        i = bracket_end + 1
        if i < len(nodelist) and nodelist[i] == ",":
            i += 1

    return nodes


def parse_sinfo(output: str) -> Dict[str, PartitionInfo]:
    """Parse sinfo output into partition info."""
    partitions: Dict[str, PartitionInfo] = {}
    lines = output.strip().splitlines()

    for line in lines:
        line = line.strip()
        if not line or line.startswith("PARTITION"):
            continue

        parts = line.split()
        if len(parts) < 6:
            continue

        name = parts[0].rstrip("*")
        is_default = parts[0].endswith("*")
        avail = parts[1]
        timelimit = parts[2]
        _node_count = parts[3]
        state = parts[4].lower()
        nodelist = parts[5] if len(parts) > 5 else ""

        if name not in partitions:
            partitions[name] = PartitionInfo(
                name=name,
                avail=avail,
                timelimit=timelimit,
            )

        if nodelist:
            expanded = expand_nodelist(nodelist)
            if state in partitions[name].nodes_by_state:
                partitions[name].nodes_by_state[state].extend(expanded)
            else:
                partitions[name].nodes_by_state[state] = expanded

    return partitions


def _parse_gres_string(gres_str: str) -> List[GresInfo]:
    """Parse GRES string like 'gpu:nvidia_a30_2g.12gb:4(S:4-5,10-11)'."""
    gres_list: List[GresInfo] = []
    if not gres_str or gres_str == "(null)":
        return gres_list

    # Remove ALL socket binding info before splitting on commas,
    # since socket specs contain commas like (S:4-5,10-11)
    cleaned = re.sub(r"\(S:[^)]*\)", "", gres_str)

    for entry in cleaned.split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split(":")
        if len(parts) >= 3 and parts[0] == "gpu":
            gpu_type = parts[1]
            try:
                count = int(parts[2])
            except ValueError:
                count = 1
            gres_list.append(GresInfo(name="gpu", gpu_type=gpu_type, count=count))
        elif len(parts) == 2 and parts[0] == "gpu":
            try:
                count = int(parts[1])
            except ValueError:
                count = 1
            gres_list.append(GresInfo(name="gpu", gpu_type="gpu", count=count))

    return gres_list


def _parse_tres_gpus(tres_str: str) -> List[GresInfo]:
    """Parse GPU info from AllocTRES string like 'cpu=35,mem=913G,gres/gpu=1,gres/gpu:nvidia_a30=1'."""
    gres_list: List[GresInfo] = []
    if not tres_str:
        return gres_list

    for entry in tres_str.split(","):
        entry = entry.strip()
        if entry.startswith("gres/gpu:"):
            # Specific GPU type allocation
            rest = entry[len("gres/gpu:"):]
            if "=" in rest:
                gpu_type, count_s = rest.rsplit("=", 1)
                try:
                    count = int(count_s)
                except ValueError:
                    count = 0
                gres_list.append(GresInfo(name="gpu", gpu_type=gpu_type, count=count))
        elif entry.startswith("gres/gpu="):
            # Generic GPU allocation — skip if we already have typed entries
            pass

    return gres_list


def parse_scontrol_node(output: str) -> Optional[NodeInfo]:
    """Parse output of `scontrol show node <name>`."""
    if not output.strip():
        return None

    # Join continuation lines
    text = output.replace("\n   ", " ").replace("\n  ", " ")

    def _get(key: str) -> str:
        pattern = rf"{key}=(\S+)"
        m = re.search(pattern, text)
        return m.group(1) if m else ""

    name = _get("NodeName")
    if not name:
        return None

    node = NodeInfo(name=name)
    node.arch = _get("Arch")
    node.cores_per_socket = int(_get("CoresPerSocket") or 0)
    node.cpu_alloc = int(_get("CPUAlloc") or 0)
    node.cpu_total = int(_get("CPUTot") or 0)
    try:
        node.cpu_load = float(_get("CPULoad") or 0)
    except ValueError:
        node.cpu_load = 0.0
    node.real_memory_mb = int(_get("RealMemory") or 0)
    node.alloc_memory_mb = int(_get("AllocMem") or 0)
    node.free_memory_mb = int(_get("FreeMem") or 0)
    node.sockets = int(_get("Sockets") or 1)
    node.threads_per_core = int(_get("ThreadsPerCore") or 1)
    node.state = _get("State")
    node.cfg_tres = _get("CfgTRES")
    node.alloc_tres = _get("AllocTRES")

    partitions_str = _get("Partitions")
    if partitions_str:
        node.partitions = [p.strip() for p in partitions_str.split(",") if p.strip()]

    gres_str = _get("Gres")
    node.gres = _parse_gres_string(gres_str)

    # Parse allocated GPUs from AllocTRES
    node.gres_alloc = _parse_tres_gpus(node.alloc_tres)

    return node


def parse_scontrol_nodes_batch(output: str) -> List[NodeInfo]:
    """Parse output of `scontrol show node` (all nodes at once)."""
    nodes: List[NodeInfo] = []
    # scontrol separates nodes with blank lines
    blocks = re.split(r"\n\s*\n", output)
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        node = parse_scontrol_node(block)
        if node:
            nodes.append(node)
    return nodes
