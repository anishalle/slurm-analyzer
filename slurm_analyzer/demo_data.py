"""Sample Slurm data for demo mode — based on a real cluster layout."""

DEMO_SINFO = """\
PARTITION  AVAIL  TIMELIMIT  NODES  STATE NODELIST
normal*       up 2-00:00:00      1  drain c-05-01
normal*       up 2-00:00:00     18    mix c-01-[12-14,16],c-02-[13,16-18],c-03-[02-05,12,14,17],c-05-[03-04],c-06-10
normal*       up 2-00:00:00     46  alloc c-01-[04-06,11,15,17-18],c-02-[11-12,14-15],c-03-[01,06-11,15-16,18],c-04-[01-17],c-05-[02,05-09],c-06-[06-07]
normal*       up 2-00:00:00     13   idle c-01-[07-10],c-02-[07-10],c-03-13,c-04-18,c-06-[05,09,11]
a30           up 2-00:00:00      2   resv g-01-01,g-02-01
a30-2.12gb    up 2-00:00:00      1    mix g-03-01
a30-4.6gb     up 2-00:00:00      1    mix g-04-01
dev           up    2:00:00      8   idle c-01-[01-02],c-02-[01-06]
h100          up 2-00:00:00      3    mix g-04-02,g-05-01,g-06-01
vdi           up    8:00:00      2   idle v-05-[01-02]
"""

# Generate scontrol output for all nodes referenced in sinfo
def _make_cpu_node(name: str, state: str, partition: str, cpu_alloc: int = 0, mem_alloc: int = 0) -> str:
    cpu_total = 64
    real_mem = 256000
    return (
        f"NodeName={name} Arch=x86_64 CoresPerSocket=32\n"
        f"   CPUAlloc={cpu_alloc} CPUEfctv=64 CPUTot={cpu_total} CPULoad={cpu_alloc * 0.8:.2f}\n"
        f"   AvailableFeatures=(null)\n"
        f"   ActiveFeatures=(null)\n"
        f"   Gres=(null)\n"
        f"   NodeAddr={name} NodeHostName={name} Version=24.11.5\n"
        f"   OS=Linux 5.14.0-503.40.1.el9_5.x86_64 #1 SMP\n"
        f"   RealMemory={real_mem} AllocMem={mem_alloc} FreeMem={real_mem - mem_alloc - 5000} Sockets=2 Boards=1\n"
        f"   State={state} ThreadsPerCore=1 TmpDisk=0 Weight=1 Owner=N/A MCS_label=N/A\n"
        f"   Partitions={partition}\n"
        f"   BootTime=2025-08-10T08:13:34 SlurmdStartTime=2026-03-29T00:00:02\n"
        f"   LastBusyTime=2026-03-31T09:29:42 ResumeAfterTime=None\n"
        f"   CfgTRES=cpu={cpu_total},mem=250G,billing={cpu_total}\n"
        f"   AllocTRES={'cpu=' + str(cpu_alloc) + ',mem=' + str(mem_alloc // 1024) + 'G' if cpu_alloc > 0 else ''}\n"
        f"   CapWatts=n/a\n"
        f"   CurrentWatts=0 AveWatts=0\n"
        f"   ExtSensorsJoules=0 ExtSensorsWatts=0 ExtSensorsTemp=0\n"
    )


def _make_gpu_node(name: str, state: str, partition: str, gpu_type: str, gpu_total: int,
                   gpu_alloc: int, cpu_alloc: int, mem_alloc: int) -> str:
    cpu_total = 128
    real_mem = 1024000
    alloc_tres = ""
    if cpu_alloc > 0:
        alloc_tres = f"cpu={cpu_alloc},mem={mem_alloc // 1024}G"
        if gpu_alloc > 0:
            alloc_tres += f",gres/gpu={gpu_alloc},gres/gpu:{gpu_type}={gpu_alloc}"

    return (
        f"NodeName={name} Arch=x86_64 CoresPerSocket=64\n"
        f"   CPUAlloc={cpu_alloc} CPUEfctv=128 CPUTot={cpu_total} CPULoad={cpu_alloc * 0.9:.2f}\n"
        f"   AvailableFeatures=(null)\n"
        f"   ActiveFeatures=(null)\n"
        f"   Gres=gpu:{gpu_type}:{gpu_total}(S:4-5,10-11)\n"
        f"   NodeAddr={name} NodeHostName={name} Version=24.11.5\n"
        f"   OS=Linux 5.14.0-503.40.1.el9_5.x86_64 #1 SMP\n"
        f"   RealMemory={real_mem} AllocMem={mem_alloc} FreeMem={real_mem - mem_alloc - 20000} Sockets=2 Boards=1\n"
        f"   State={state} ThreadsPerCore=1 TmpDisk=0 Weight=1 Owner=N/A MCS_label=N/A\n"
        f"   Partitions={partition}\n"
        f"   BootTime=2025-08-10T08:13:34 SlurmdStartTime=2026-03-29T00:00:02\n"
        f"   LastBusyTime=2026-03-31T09:29:42 ResumeAfterTime=None\n"
        f"   CfgTRES=cpu={cpu_total},mem=1000G,billing={cpu_total},gres/gpu={gpu_total},gres/gpu:{gpu_type}={gpu_total}\n"
        f"   AllocTRES={alloc_tres}\n"
        f"   CapWatts=n/a\n"
        f"   CurrentWatts=0 AveWatts=0\n"
        f"   ExtSensorsJoules=0 ExtSensorsWatts=0 ExtSensorsTemp=0\n"
    )


def _make_vdi_node(name: str) -> str:
    return (
        f"NodeName={name} Arch=x86_64 CoresPerSocket=16\n"
        f"   CPUAlloc=0 CPUEfctv=32 CPUTot=32 CPULoad=0.10\n"
        f"   AvailableFeatures=(null)\n"
        f"   ActiveFeatures=(null)\n"
        f"   Gres=(null)\n"
        f"   NodeAddr={name} NodeHostName={name} Version=24.11.5\n"
        f"   OS=Linux 5.14.0-503.40.1.el9_5.x86_64 #1 SMP\n"
        f"   RealMemory=128000 AllocMem=0 FreeMem=120000 Sockets=2 Boards=1\n"
        f"   State=IDLE ThreadsPerCore=1 TmpDisk=0 Weight=1 Owner=N/A MCS_label=N/A\n"
        f"   Partitions=vdi\n"
        f"   BootTime=2025-08-10T08:13:34 SlurmdStartTime=2026-03-29T00:00:02\n"
        f"   LastBusyTime=2026-03-31T09:29:42 ResumeAfterTime=None\n"
        f"   CfgTRES=cpu=32,mem=125G,billing=32\n"
        f"   AllocTRES=\n"
        f"   CapWatts=n/a\n"
        f"   CurrentWatts=0 AveWatts=0\n"
        f"   ExtSensorsJoules=0 ExtSensorsWatts=0 ExtSensorsTemp=0\n"
    )


def _build_demo_scontrol() -> str:
    blocks = []

    # normal partition — drain
    blocks.append(_make_cpu_node("c-05-01", "DRAINED", "normal", 0, 0))

    # normal partition — mix nodes
    mix_nodes = [
        "c-01-12", "c-01-13", "c-01-14", "c-01-16",
        "c-02-13", "c-02-16", "c-02-17", "c-02-18",
        "c-03-02", "c-03-03", "c-03-04", "c-03-05", "c-03-12", "c-03-14", "c-03-17",
        "c-05-03", "c-05-04",
        "c-06-10",
    ]
    for i, n in enumerate(mix_nodes):
        alloc_cpu = 20 + (i * 3) % 40
        alloc_mem = (alloc_cpu * 3500)
        blocks.append(_make_cpu_node(n, "MIXED", "normal", alloc_cpu, alloc_mem))

    # normal partition — alloc nodes
    alloc_nodes = [
        "c-01-04", "c-01-05", "c-01-06", "c-01-11", "c-01-15", "c-01-17", "c-01-18",
        "c-02-11", "c-02-12", "c-02-14", "c-02-15",
        "c-03-01", "c-03-06", "c-03-07", "c-03-08", "c-03-09", "c-03-10", "c-03-11",
        "c-03-15", "c-03-16", "c-03-18",
        "c-04-01", "c-04-02", "c-04-03", "c-04-04", "c-04-05", "c-04-06", "c-04-07",
        "c-04-08", "c-04-09", "c-04-10", "c-04-11", "c-04-12", "c-04-13", "c-04-14",
        "c-04-15", "c-04-16", "c-04-17",
        "c-05-02", "c-05-05", "c-05-06", "c-05-07", "c-05-08", "c-05-09",
        "c-06-06", "c-06-07",
    ]
    for n in alloc_nodes:
        blocks.append(_make_cpu_node(n, "ALLOCATED", "normal", 64, 240000))

    # normal partition — idle nodes
    idle_nodes = [
        "c-01-07", "c-01-08", "c-01-09", "c-01-10",
        "c-02-07", "c-02-08", "c-02-09", "c-02-10",
        "c-03-13", "c-04-18",
        "c-06-05", "c-06-09", "c-06-11",
    ]
    for n in idle_nodes:
        blocks.append(_make_cpu_node(n, "IDLE", "normal", 0, 0))

    # a30 partition — reserved
    blocks.append(_make_gpu_node("g-01-01", "RESERVED", "a30", "nvidia_a30", 4, 0, 0, 0))
    blocks.append(_make_gpu_node("g-02-01", "RESERVED", "a30", "nvidia_a30", 4, 0, 0, 0))

    # a30-2.12gb — mixed
    blocks.append(_make_gpu_node("g-03-01", "MIXED", "a30-2.12gb", "nvidia_a30_2g.12gb", 4, 1, 35, 934912))

    # a30-4.6gb — mixed
    blocks.append(_make_gpu_node("g-04-01", "MIXED", "a30-4.6gb", "nvidia_a30_4g.6gb", 4, 2, 64, 512000))

    # dev partition — idle
    dev_nodes = ["c-01-01", "c-01-02", "c-02-01", "c-02-02", "c-02-03", "c-02-04", "c-02-05", "c-02-06"]
    for n in dev_nodes:
        blocks.append(_make_cpu_node(n, "IDLE", "dev", 0, 0))

    # h100 — mixed
    blocks.append(_make_gpu_node("g-04-02", "MIXED", "h100", "nvidia_h100", 8, 5, 80, 700000))
    blocks.append(_make_gpu_node("g-05-01", "MIXED", "h100", "nvidia_h100", 8, 3, 48, 400000))
    blocks.append(_make_gpu_node("g-06-01", "MIXED", "h100", "nvidia_h100", 8, 6, 96, 800000))

    # vdi
    blocks.append(_make_vdi_node("v-05-01"))
    blocks.append(_make_vdi_node("v-05-02"))

    return "\n\n".join(blocks)


DEMO_SCONTROL = _build_demo_scontrol()
