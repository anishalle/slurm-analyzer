"""Collect Slurm cluster data by running sinfo and scontrol commands."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from slurm_analyzer.parser import (
    NodeInfo,
    PartitionInfo,
    parse_scontrol_nodes_batch,
    parse_sinfo,
)


@dataclass
class ClusterData:
    partitions: Dict[str, PartitionInfo] = field(default_factory=dict)
    nodes: Dict[str, NodeInfo] = field(default_factory=dict)


def _run(cmd: List[str], timeout: int = 30) -> Optional[str]:
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
        if result.returncode != 0:
            return None
        return result.stdout
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


def collect_live() -> ClusterData:
    """Collect cluster data from live Slurm commands."""
    data = ClusterData()

    # Get partition info
    sinfo_out = _run(["sinfo"])
    if sinfo_out is None:
        raise RuntimeError(
            "Failed to run 'sinfo'. Are you on a Slurm cluster?"
        )
    data.partitions = parse_sinfo(sinfo_out)

    # Get ALL node info in one call — much faster than per-node
    scontrol_out = _run(["scontrol", "show", "node"], timeout=60)
    if scontrol_out is None:
        raise RuntimeError("Failed to run 'scontrol show node'.")
    all_nodes = parse_scontrol_nodes_batch(scontrol_out)
    data.nodes = {n.name: n for n in all_nodes}

    return data


def collect_demo() -> ClusterData:
    """Return sample cluster data for demo/testing."""
    from slurm_analyzer.demo_data import DEMO_SINFO, DEMO_SCONTROL
    data = ClusterData()
    data.partitions = parse_sinfo(DEMO_SINFO)
    all_nodes = parse_scontrol_nodes_batch(DEMO_SCONTROL)
    data.nodes = {n.name: n for n in all_nodes}
    return data
