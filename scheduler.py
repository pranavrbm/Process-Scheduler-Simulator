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


    