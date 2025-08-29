from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import argparse, csv, math, os
from copy import deepcopy
import matplotlib.pyplot as plt

@dataclass
class Proc:
    pid: str
    arrival: int
    burst: int
    priority: int = 0
    remaining: int = field(init=False)
    first_start: Optional[int] = None
    completion: Optional[int] = None
    # internal for aging:
    waited_since: Optional[int] = None   # when it entered ready (for discrete aging)

    def __post_init__(self):
        self.remaining = self.burst

def read_processes_csv(path: str) -> List[Proc]:
    procs: List[Proc] = []
    with open(path, newline="") as f:
        r = csv.DictReader(f)
        for i, row in enumerate(r, 1):
            pid = row.get("pid") or f"P{i}"
            arrival = int(row.get("arrival", "0"))
            burst = int(row.get("burst", "0"))
            prio = int(row.get("priority", "0"))
            procs.append(Proc(pid=pid, arrival=arrival, burst=burst, priority=prio))
    if not procs:
        raise ValueError("No processes found in CSV.")
    return procs


    Timeline = List[Tuple[int, str]]  # (time, label) label is PID or 'IDLE' or 'END'

def gantt_segments(timeline: Timeline) -> List[Tuple[int, int, str]]:
    segs = []
    for i in range(len(timeline) - 1):
        t0, lab = timeline[i]
        t1, _ = timeline[i + 1]
        if t1 > t0:
            segs.append((t0, t1, lab))
    return segs

def gantt_text(timeline: Timeline) -> str:
    parts = []
    for t0, t1, lab in gantt_segments(timeline):
        parts.append(f"[{t0}-{t1}) {lab}")
    return " | ".join(parts)

def plot_gantt(timeline: Timeline, title: str, out_path: str):
    # One horizontal bar per PID (ignore IDLE)
    segs = [s for s in gantt_segments(timeline) if s[2] != "IDLE" and s[2] != "END"]
    pids = sorted({lab for _, _, lab in segs})
    pid_to_y = {pid: i for i, pid in enumerate(pids)}
    plt.figure(figsize=(10, max(2, 0.5*len(pids))))
    for t0, t1, lab in segs:
        y = pid_to_y[lab]
        plt.barh(y, width=t1 - t0, left=t0)  # no explicit colors (per spec)
        plt.text(t0 + (t1 - t0)/2, y, lab, va='center', ha='center')
    plt.yticks(range(len(pids)), pids)
    plt.xlabel("Time")
    plt.title(title)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()

def compute_metrics(procs: List[Proc]) -> Dict[str, Dict[str, float]]:
    out = {}
    for p in procs:
        if p.completion is None or p.first_start is None:
            raise ValueError(f"Incomplete metrics for {p.pid}")
        tat = p.completion - p.arrival
        wt  = tat - p.burst
        rt  = p.first_start - p.arrival
        out[p.pid] = {
            "AT": p.arrival, "BT": p.burst, "PRI": p.priority,
            "CT": p.completion, "TAT": tat, "WT": wt, "RT": rt
        }
    return out

def summarize(metrics: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    n = len(metrics)
    avg_tat = sum(m["TAT"] for m in metrics.values()) / n
    avg_wt  = sum(m["WT"]  for m in metrics.values()) / n
    avg_rt  = sum(m["RT"]  for m in metrics.values()) / n
    makespan = max(m["CT"] for m in metrics.values())
    return {"avg_TAT": avg_tat, "avg_WT": avg_wt, "avg_RT": avg_rt, "makespan": makespan}

def run_fcfs(procs: List[Proc], ctx_cost=0) -> Timeline:
    t = 0
    timeline: Timeline = []
    order = sorted(procs, key=lambda p: (p.arrival, p.pid))
    for idx, p in enumerate(order):
        if t < p.arrival:
            timeline.append((t, "IDLE"))
            t = p.arrival
        # context switch cost if switching from another PID (not from start/IDLE)
        if timeline and timeline[-1][1] not in ("IDLE", p.pid):
            t += ctx_cost
        timeline.append((t, p.pid))
        if p.first_start is None:
            p.first_start = t
        t += p.burst
        p.remaining = 0
        p.completion = t
    timeline.append((t, "END"))
    return timeline
