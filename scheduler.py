#!/usr/bin/env python3
"""
Process Scheduler Simulator (Upgraded)
- Reads processes from CSV
- Schedulers: FCFS, SJF (NP), SRTF, Priority (preemptive with optional aging), Round Robin
- Context switch cost
- Pretty Gantt charts (matplotlib) saved to PNG
- Compare-all mode: runs all algos on same input, writes summary CSV and charts

CSV format (header required):
pid,arrival,burst,priority
P1,0,7,2
P2,2,4,1
P3,4,1,3
P4,5,4,2

Usage examples:
  python scheduler_plus.py --input processes.csv --algo rr --quantum 2 --ctx 1
  python scheduler_plus.py --input processes.csv --algo priority --aging --aging-interval 3
  python scheduler_plus.py --input processes.csv --compare --quantum 3 --ctx 1 --aging --aging-interval 4
"""

from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import argparse, csv, math, os
from copy import deepcopy
import matplotlib.pyplot as plt

# ---------------- Data Model ----------------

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


# ---------------- I/O ----------------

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


# ---------------- Utility: Gantt & Metrics ----------------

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


# ---------------- Schedulers ----------------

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

def run_sjf_np(procs: List[Proc], ctx_cost=0) -> Timeline:
    t = 0
    n = len(procs)
    done = 0
    timeline: Timeline = []
    ready: List[Proc] = []
    not_arrived = sorted(procs, key=lambda p: (p.arrival, p.pid))

    last_pid = None
    while done < n:
        while not_arrived and not_arrived[0].arrival <= t:
            ready.append(not_arrived.pop(0))
        if not ready:
            # idle until next arrival
            if not timeline or timeline[-1][1] != "IDLE":
                timeline.append((t, "IDLE"))
            t = not_arrived[0].arrival
            continue
        p = min(ready, key=lambda x: (x.burst, x.arrival, x.pid))
        ready.remove(p)
        if last_pid is not None and last_pid != p.pid:
            t += ctx_cost
        timeline.append((t, p.pid))
        if p.first_start is None:
            p.first_start = t
        t += p.burst
        p.remaining = 0
        p.completion = t
        last_pid = p.pid
        done += 1
    timeline.append((t, "END"))
    return timeline

def run_srtf(procs: List[Proc], ctx_cost=0) -> Timeline:
    t = 0
    done = 0
    n = len(procs)
    timeline: Timeline = []
    ready: List[Proc] = []
    by_arrival = sorted(procs, key=lambda p: (p.arrival, p.pid))

    last_pid = None
    while done < n:
        while by_arrival and by_arrival[0].arrival <= t:
            p = by_arrival.pop(0)
            ready.append(p)
            if p.waited_since is None:
                p.waited_since = t
        if not ready:
            if by_arrival:
                if not timeline or timeline[-1][1] != "IDLE":
                    timeline.append((t, "IDLE"))
                t = by_arrival[0].arrival
                continue
            else:
                break
        p = min(ready, key=lambda x: (x.remaining, x.arrival, x.pid))
        if last_pid is not None and last_pid != p.pid:
            t += ctx_cost
        timeline.append((t, p.pid))
        if p.first_start is None:
            p.first_start = t
        # run one unit
        t += 1
        p.remaining -= 1
        # others are waiting
        for q in ready:
            if q is not p and q.waited_since is None:
                q.waited_since = t-1
        if p.remaining == 0:
            p.completion = t
            ready.remove(p)
            done += 1
            last_pid = None
        else:
            last_pid = p.pid
    timeline.append((t, "END"))
    return timeline

def run_priority(preemptive: bool, procs: List[Proc], ctx_cost=0,
                 aging: bool=False, aging_interval: int=0, min_priority: int=0) -> Timeline:
    """
    Preemptive priority (default) with optional discrete aging:
    - Every 'aging_interval' units of waiting in the ready queue, decrease effective priority by 1
      (i.e., better priority), bounded by min_priority.
    Non-preemptive mode also supported (no aging impact while running to completion).
    """
    t = 0
    done = 0
    n = len(procs)
    timeline: Timeline = []
    ready: List[Proc] = []
    by_arrival = sorted(procs, key=lambda p: (p.arrival, p.pid))
    last_pid = None

    # Track effective priority separately when aging enabled
    effective_prio: Dict[str, int] = {p.pid: p.priority for p in procs}
    waited_time: Dict[str, int] = {p.pid: 0 for p in procs}

    def update_aging(delta_wait=1):
        if not aging or aging_interval <= 0:
            return
        for q in ready:
            waited_time[q.pid] += delta_wait
            while waited_time[q.pid] >= aging_interval and effective_prio[q.pid] > min_priority:
                effective_prio[q.pid] -= 1
                waited_time[q.pid] -= aging_interval

    while done < n:
        while by_arrival and by_arrival[0].arrival <= t:
            q = by_arrival.pop(0)
            ready.append(q)
            # reset waiting counters for newly ready
            waited_time[q.pid] = 0
            effective_prio[q.pid] = q.priority

        if not ready:
            if by_arrival:
                if not timeline or timeline[-1][1] != "IDLE":
                    timeline.append((t, "IDLE"))
                # advance t to next arrival; everyone waiting gets no extra (no ready)
                t = by_arrival[0].arrival
                continue
            else:
                break

        if preemptive:
            # choose smallest effective priority
            p = min(ready, key=lambda x: (effective_prio[x.pid], x.arrival, x.pid))
            if last_pid is not None and last_pid != p.pid:
                t += ctx_cost
            timeline.append((t, p.pid))
            if p.first_start is None:
                p.first_start = t
            # run 1 unit
            t += 1
            p.remaining -= 1
            # aging: all *other* ready processes waited 1
            update_aging(delta_wait=1)
            if p.remaining == 0:
                p.completion = t
                ready.remove(p)
                done += 1
                last_pid = None
                # clear counters to keep dicts small (optional)
                waited_time.pop(p.pid, None)
                effective_prio.pop(p.pid, None)
            else:
                last_pid = p.pid
        else:
            # Non-preemptive: pick best effective priority and run to completion
            p = min(ready, key=lambda x: (effective_prio[x.pid], x.arrival, x.pid))
            ready.remove(p)
            if last_pid is not None and last_pid != p.pid:
                t += ctx_cost
            timeline.append((t, p.pid))
            if p.first_start is None:
                p.first_start = t
            # while p runs, other ready processes wait and may age
            run_time = p.remaining
            # Apply aging in blocks if desired
            if aging and aging_interval > 0:
                # advance time in chunks so aging ticks correctly
                while run_time > 0:
                    step = min(aging_interval, run_time)
                    t += step
                    p.remaining -= step
                    update_aging(delta_wait=step)
                assert p.remaining == 0
            else:
                t += run_time
                p.remaining = 0
            p.completion = t
            done += 1
            last_pid = p.pid

    timeline.append((t, "END"))
    return timeline

def run_rr(procs: List[Proc], quantum=2, ctx_cost=0) -> Timeline:
    t = 0
    timeline: Timeline = []
    queue: List[Proc] = []
    by_arrival = sorted(procs, key=lambda p: (p.arrival, p.pid))
    i = 0

    def enqueue_arrivals(up_to_time):
        nonlocal i
        while i < len(by_arrival) and by_arrival[i].arrival <= up_to_time:
            queue.append(by_arrival[i]); i += 1

    enqueue_arrivals(t)
    if not queue and i < len(by_arrival):
        timeline.append((t, "IDLE"))
        t = by_arrival[i].arrival
        enqueue_arrivals(t)

    last_pid = None
    while queue or i < len(by_arrival):
        if not queue:
            if not timeline or timeline[-1][1] != "IDLE":
                timeline.append((t, "IDLE"))
            t = by_arrival[i].arrival
            enqueue_arrivals(t)
            continue
        p = queue.pop(0)
        if last_pid is not None and last_pid != p.pid:
            t += ctx_cost
        timeline.append((t, p.pid))
        if p.first_start is None:
            p.first_start = t
        slice_time = min(quantum, p.remaining)
        start = t
        t += slice_time
        p.remaining -= slice_time
        # arrivals during the slice join after the slice ends
        enqueue_arrivals(t)
        if p.remaining > 0:
            queue.append(p)
            last_pid = p.pid
        else:
            p.completion = t
            last_pid = None
    timeline.append((t, "END"))
    return timeline


# ---------------- Runner / CLI ----------------

def clone_procs(procs: List[Proc]) -> List[Proc]:
    return [deepcopy(p) for p in procs]

def run_one(algo: str, base_procs: List[Proc], outdir: str,
            quantum: int, ctx_cost: int, aging: bool, aging_interval: int) -> Dict[str, float]:
    procs = clone_procs(base_procs)
    if algo == "fcfs":
        timeline = run_fcfs(procs, ctx_cost=ctx_cost)
        title = "FCFS"
    elif algo == "sjf":
        timeline = run_sjf_np(procs, ctx_cost=ctx_cost)
        title = "SJF (Non-Preemptive)"
    elif algo == "srtf":
        timeline = run_srtf(procs, ctx_cost=ctx_cost)
        title = "SRTF"
    elif algo == "priority":
        timeline = run_priority(True, procs, ctx_cost=ctx_cost,
                                aging=aging, aging_interval=aging_interval, min_priority=0)
        title = f"Priority Preemptive{' + Aging' if aging else ''}"
    elif algo == "rr":
        timeline = run_rr(procs, quantum=quantum, ctx_cost=ctx_cost)
        title = f"Round Robin (q={quantum})"
    else:
        raise ValueError("Unknown algo")

    # Output
    txt = gantt_text(timeline)
    print(f"\n== {title} ==\nGantt: {txt}")
    metrics = compute_metrics(procs)
    for pid in sorted(metrics):
        m = metrics[pid]
        print(f"{pid:>3} AT={m['AT']} BT={m['BT']} PRI={m['PRI']} "
              f"CT={m['CT']} TAT={m['TAT']} WT={m['WT']} RT={m['RT']}")
    sm = summarize(metrics)
    print(f"Averages: TAT={sm['avg_TAT']:.2f} WT={sm['avg_WT']:.2f} RT={sm['avg_RT']:.2f}  Makespan={sm['makespan']}")

    # Gantt chart PNG
    os.makedirs(outdir, exist_ok=True)
    png_path = os.path.join(outdir, f"{algo}_gantt.png")
    plot_gantt(timeline, title, png_path)
    print(f"Saved Gantt chart: {png_path}")
    return sm

def main():
    ap = argparse.ArgumentParser(description="Advanced Process Scheduler Simulator")
    ap.add_argument("--input", required=True, help="Path to CSV with processes")
    ap.add_argument("--algo", choices=["fcfs","sjf","srtf","priority","rr"], default="fcfs")
    ap.add_argument("--quantum", type=int, default=2, help="Time quantum for RR")
    ap.add_argument("--ctx", type=int, default=0, help="Context switch cost (time units)")
    ap.add_argument("--aging", action="store_true", help="Enable aging (priority only)")
    ap.add_argument("--aging-interval", type=int, default=3,
                    help="Every N waiting time units, effective priority improves by 1 (priority decreases by 1)")
    ap.add_argument("--compare", action="store_true", help="Run all algorithms and save summary CSV + charts")
    ap.add_argument("--outdir", default="scheduler_outputs", help="Output directory")
    args = ap.parse_args()

    base = read_processes_csv(args.input)

    if args.compare:
        algos = ["fcfs", "sjf", "srtf", "priority", "rr"]
        rows = []
        for a in algos:
            sm = run_one(a, base, args.outdir, args.quantum, args.ctx, args.aging, args.aging_interval)
            sm_row = {"algo": a, **sm}
            rows.append(sm_row)
        # write summary CSV
        summary_path = os.path.join(args.outdir, "summary.csv")
        with open(summary_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["algo","avg_TAT","avg_WT","avg_RT","makespan"])
            w.writeheader(); w.writerows(rows)
        print(f"\nSaved summary: {summary_path}")
    else:
        run_one(args.algo, base, args.outdir, args.quantum, args.ctx, args.aging, args.aging_interval)

if __name__ == "__main__":
    main()
