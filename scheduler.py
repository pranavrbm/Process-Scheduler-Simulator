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
