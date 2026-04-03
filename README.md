# slurm-analyzer

Analyze Slurm cluster resources — see available GPUs, idle nodes, max allocatable CPUs/memory, and get ready-to-copy `srun`/`sbatch` commands.

## Install on HPC

**1. Clone and set up the project**

```bash
cd /home/axa230262/programs   # or wherever you keep tools
git clone https://github.com/anishalle/slurm-analyzer.git
cd slurm-analyzer
uv venv && uv add rich click
```

**2. Install the `sla` command**

Option A — compile a native binary (recommended):
```bash
make -C bin/
make -C bin/ install
```

Option B — use the shell script (no compiler needed):
```bash
chmod +x bin/sla
cp bin/sla ~/.local/bin/sla
```

**3. Add `~/.local/bin` to your PATH** (skip if already there)

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

**4. Run it**

```bash
sla
```

If you move the project directory, recompile (`make -C bin/`) or update `SLA_PROJECT_DIR` at the top of `~/.local/bin/sla` (shell script) / rebuild with `make -C bin/ PROJECT_DIR=/new/path`.

---

## Usage

```
sla                       # cluster overview
sla gpus                  # per-GPU-node breakdown + allocation commands
sla mpi                   # multi-node / MPI recommendations
sla nodes                 # all nodes with CPU, memory, GPU utilization
sla -p <partition> nodes  # filter to a specific partition
sla --json                # machine-readable output
sla --no-color            # plain text (good for scripts/logs)
sla --demo                # try it without a Slurm cluster
```

---

## What it shows

**Overview** (`sla`)
- Cluster-wide CPU, memory, and GPU utilization bars
- Partition table: idle / mixed / alloc / other node counts, GPU types
- GPU availability: free vs. used per GPU type and partition
- Max allocatable single-node configs with ready-to-run `srun` commands

**GPU detail** (`sla gpus`)
- Per-node GPU free/total, CPU free/total, memory free/total
- Quick `srun` commands for every node with free GPUs

**MPI / multi-node** (`sla mpi`)
- Uniform node sets per partition (min resources across available nodes)
- Example `srun` and `sbatch` commands for CPU-only and GPU MPI jobs
- Tips for OpenMP+MPI hybrid, PyTorch DDP, and Horovod

**Node detail** (`sla nodes`)
- Full per-node table with utilization bars for CPU and memory
