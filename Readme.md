# 🖥️ Process Scheduler Simulator

A Python-based **Operating Systems mini-project** that simulates CPU scheduling algorithms.  
Supports **FCFS, SJF, SRTF, Priority (with optional Aging), and Round Robin**.

Generates:

-   **Gantt charts** (PNG images)
-   **Per-process metrics** (CT, TAT, WT, RT)
-   **Average comparisons**
-   Optional **summary CSV** when running all algorithms

---

## 📚 Concepts Covered

This simulator demonstrates:

-   **CPU Scheduling** in Operating Systems
-   **Preemptive vs Non-preemptive** scheduling
-   **Context Switching Overhead**
-   **Starvation & Aging** in Priority scheduling
-   **Performance Metrics**
    -   Completion Time (CT)
    -   Turnaround Time (TAT)
    -   Waiting Time (WT)
    -   Response Time (RT)
    -   Makespan (total schedule length)

---

## 📂 Project Structure

```
.
├── scheduler_plus.py # Main simulator
├── processes.csv # Input file (sample)
├── scheduler_outputs/ # Output charts + summary CSV
└── README.md # This file
```

---

## ⚙️ Requirements

-   Python **3.8+**
-   Libraries:
    -   `matplotlib`

Install dependencies:

```bash
pip install matplotlib
```

📑 Input Format
Processes are provided via a CSV file:

```csv
pid,arrival,burst,priority
P1,0,7,2
P2,2,4,1
P3,4,1,3
P4,5,4,2
```

-   pid: Process ID (string)

-   arrival: Arrival time

-   burst: CPU burst time

-   priority: (lower = higher priority)

▶️ How to Run

1. Single Algorithm
   Run one algorithm with a given process set:

```bash
# FCFS
python scheduler_plus.py --input processes.csv --algo fcfs

# SJF (Non-preemptive)
python scheduler_plus.py --input processes.csv --algo sjf

# SRTF (Preemptive SJF)
python scheduler_plus.py --input processes.csv --algo srtf

# Priority (Preemptive) with Aging
python scheduler_plus.py --input processes.csv --algo priority --aging --aging-interval 3

# Round Robin with quantum 3 and context switch cost 1
python scheduler_plus.py --input processes.csv --algo rr --quantum 3 --ctx 1
```

2. Compare All Algorithms

Run all algorithms (FCFS, SJF, SRTF, Priority, RR) on the same input:

```bash
python scheduler_plus.py --input processes.csv --compare --quantum 3 --ctx 1 --aging --aging-interval 3
```

This will generate:

-   One Gantt chart PNG per algorithm

-   summary.csv with average TAT/WT/RT & makespan

📊 Outputs

1. Console

    - Text-based Gantt chart
    - Per-process metrics
    - Average stats

    Example:

    ```makefile
    == FCFS ==
    Gantt: [0-7) P1 | [7-11) P2 | [11-12) P3 | [12-16) P4
    P1 AT=0 BT=7 PRI=2 CT=7  TAT=7 WT=0 RT=0
    P2 AT=2 BT=4 PRI=1 CT=11 TAT=9 WT=5 RT=5
    P3 AT=4 BT=1 PRI=3 CT=12 TAT=8 WT=7 RT=7
    P4 AT=5 BT=4 PRI=2 CT=16 TAT=11 WT=7 RT=7
    Averages: TAT=8.75 WT=4.75 RT=4.75  Makespan=16
    ```

2. PNG Gantt Charts

    -Stored in scheduler_outputs/
    -Example: fcfs_gantt.png, rr_gantt.png

3.Summary CSV (compare mode)

```
algo,avg_TAT,avg_WT,avg_RT,makespan
fcfs,8.75,4.75,4.75,16
sjf,7.00,3.00,3.00,12
srtf,6.50,2.50,2.50,12
priority,7.25,3.25,3.25,13
rr,8.00,4.00,4.00,14
```

📝 Notes

-   Quantum (--quantum): RR time slice (default: 2)

-   Context switch cost (--ctx): adds delay when switching processes

-   Aging (--aging): prevents starvation by improving a waiting process's priority every --aging-interval time units

-   Output directory: default is scheduler_outputs/ (can change with --outdir)
