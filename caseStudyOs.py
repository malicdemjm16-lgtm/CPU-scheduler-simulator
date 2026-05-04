"""
CPU Scheduling Algorithms Simulator
====================================
Algorithms implemented:
  - FCFS   : First Come First Serve (non-preemptive)
  - SJF    : Shortest Job First (non-preemptive)
  - SRT    : Shortest Remaining Time (preemptive)
  - RR     : Round Robin (preemptive, time-sliced)
  - PR-NP  : Priority Non-Preemptive
  - PR-P   : Priority Preemptive
  - PR-RR  : Priority + Round Robin

Layout:
  Row 0 — Algorithm | Configuration | Process Input  (equal thirds)
  Row 1 — Process Summary (65%) | Quick Stats (35%)
  Row 2 — Gantt Chart (full width, scrollable)
"""

import tkinter as tk
from tkinter import ttk, messagebox
from copy import deepcopy

# ──────────────────────────────────────────────
#  COLOUR PALETTE
# ──────────────────────────────────────────────
C = {
    "BG":          "#f0f2f5",
    "SURFACE":     "#ffffff",
    "SURFACE2":    "#f6f8fa",
    "HEADER_BG":   "#03152b",
    "BORDER":      "#d0d7de",
    "CARD_BORDER": "#d0d7de",
    "SEP":         "#e1e4e8",
    "TEXT":        "#1f2328",
    "MUTED":       "#656d76",
    "ACCENT":      "#1f2328",
    "ACCENT_BG":   "#ddf4ff",
    "QS_BG":       "#03152b",
    "QS_TEXT":     "#ffffff",
    "QS_MUTED":    "#7d9ab5",
    "QS_SEP":      "#1e3a5f",
    "QS_CARD":     "#0a2540",
    "BTN":         "#03152b",
}

# Ten distinct colours — one per process slot (wraps around if >10 processes)
PROC_COLORS = [
    "#4f8ef7", "#f97316", "#22c55e", "#e83e8c", "#a78bfa",
    "#fb923c", "#f43f5e", "#38bdf8", "#facc15", "#34d399",
]

# (Display name, badge code) pairs shown in the Algorithm panel
ALGO_LIST = [
    ("First Come First Serve",    "FCFS"),
    ("Shortest Job First",        "SJF"),
    ("Shortest Remaining Time",   "SRT"),
    ("Priority (Non-Preemptive)", "PR-NP"),
    ("Priority (Preemptive)",     "PR-P"),
    ("Round Robin",               "RR"),
    ("Priority + Round Robin",    "PR-RR"),
]

PRIORITY_OPTIONS = [
    "Lower value = Higher priority",
    "Higher value = Higher priority",
]


# ══════════════════════════════════════════════
#  DATA MODEL
# ══════════════════════════════════════════════

class Process:
    """
    Represents one process with both input and computed attributes.

    Input fields:
      pid      — unique identifier, e.g. "P1"
      arrival  — clock time when the process enters the ready queue
      burst    — total CPU time the process needs to complete
      priority — scheduling priority (interpretation depends on user setting)

    Computed after scheduling:
      finish     — clock time when the process completes
      turnaround — total time in the system  =  finish − arrival
      waiting    — time spent waiting in the queue  =  turnaround − burst
    """
    def __init__(self, pid: str, arrival: int, burst: int, priority: int = 0):
        self.pid       = pid
        self.arrival   = arrival
        self.burst     = burst
        self.priority  = priority
        self.remaining = burst  # decrements during preemptive simulation
        self.start     = -1    # -1 = "not yet started"
        self.finish    = 0
        self.waiting   = 0
        self.turnaround = 0


# ══════════════════════════════════════════════
#  SHARED UTILITY
# ══════════════════════════════════════════════

def _compute_wt_tat(procs: list) -> None:
    """
    Derive Waiting Time and Turnaround Time for every process in `procs`.
    Must be called after `finish` has been set by the scheduling algorithm.
    """
    for p in procs:
        p.turnaround = p.finish - p.arrival
        p.waiting    = p.turnaround - p.burst


def proc_color(pid: str, pid_list: list) -> str:
    """
    Return the display colour for a given PID.
    The colour is determined by the PID's position in pid_list so the same
    process always appears in the same colour across all renders.
    """
    try:
        return PROC_COLORS[pid_list.index(pid) % len(PROC_COLORS)]
    except ValueError:
        return "#888888"


def lighten_hex(hex_color: str, amount: int = 35) -> str:
    """Return a lighter shade of `hex_color` — used for Gantt block highlights."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    return "#{:02x}{:02x}{:02x}".format(
        min(255, r + amount),
        min(255, g + amount),
        min(255, b + amount),
    )


def _pid_sort_key(p) -> tuple:
    """
    Sort key for Process objects by PID.
    Extracts the numeric suffix so P1 < P2 < ... < P10 (not P1 < P10 < P2).
    Falls back to raw string comparison for non-standard PID names.
    """
    num = "".join(filter(str.isdigit, p.pid))
    return (int(num),) if num else (float("inf"), p.pid)


# ══════════════════════════════════════════════
#  SCHEDULING ALGORITHMS
# ══════════════════════════════════════════════

def run_fcfs(processes: list):
    """
    First Come First Serve — non-preemptive.
    Processes are sorted by arrival time and served in that fixed order.
    If the CPU is idle when the next process arrives, time jumps forward.

    Returns: (list[Process], gantt)
      gantt — list of (pid, start_time, end_time) tuples
    """
    procs = sorted(deepcopy(processes), key=lambda p: (p.arrival, p.pid))
    gantt, t = [], 0

    for p in procs:
        if t < p.arrival:
            t = p.arrival           # CPU idles until the process arrives
        p.start  = t
        t       += p.burst
        p.finish = t
        gantt.append((p.pid, p.start, p.finish))

    _compute_wt_tat(procs)
    return procs, gantt


def run_sjf(processes: list):
    """
    Shortest Job First — non-preemptive.
    At each decision point, select the available process with the shortest
    burst time. Once a process starts it runs to completion.

    Returns: (list[Process], gantt)
    """
    procs     = [deepcopy(p) for p in processes]
    remaining = list(procs)
    done, gantt, t = [], [], 0

    while remaining:
        # Filter to processes that have already arrived
        available = [p for p in remaining if p.arrival <= t]
        if not available:
            t = min(p.arrival for p in remaining)
            continue

        # Pick the process with the least burst (tie-break: earliest arrival)
        chosen = min(available, key=lambda p: (p.burst, p.arrival))
        remaining.remove(chosen)
        chosen.start  = t
        t            += chosen.burst
        chosen.finish = t
        gantt.append((chosen.pid, chosen.start, chosen.finish))
        done.append(chosen)

    _compute_wt_tat(done)
    return done, gantt


def run_srt(processes: list):
    """
    Shortest Remaining Time — preemptive version of SJF.
    Every time unit, the process with the least remaining burst is selected.
    Consecutive ticks for the same process are merged into one Gantt block.

    Returns: (list[Process], gantt)
    """
    procs = [deepcopy(p) for p in processes]
    n, t, done, gantt = len(procs), 0, 0, []

    while done < n:
        available = [p for p in procs if p.arrival <= t and p.remaining > 0]
        if not available:
            t += 1
            continue

        chosen = min(available, key=lambda p: (p.remaining, p.arrival))

        # Extend the last Gantt block if the same process continues
        if gantt and gantt[-1][0] == chosen.pid:
            gantt[-1] = (gantt[-1][0], gantt[-1][1], t + 1)
        else:
            gantt.append((chosen.pid, t, t + 1))

        if chosen.start == -1:
            chosen.start = t

        chosen.remaining -= 1
        t += 1

        if chosen.remaining == 0:
            chosen.finish = t
            done += 1

    _compute_wt_tat(procs)
    return procs, gantt


def run_rr(processes: list, quantum: int):
    """
    Round Robin — preemptive, time-sliced.
    Each process gets at most `quantum` time units per turn.
    Newly arriving processes join the tail of the ready queue immediately
    after the current slice ends.

    Returns: (list[Process], gantt)
    """
    procs = sorted([deepcopy(p) for p in processes], key=lambda p: p.arrival)
    n     = len(procs)
    queue, gantt, t, done, idx = [], [], 0, 0, 0

    # Seed queue with processes that are already available at time 0
    while idx < n and procs[idx].arrival <= t:
        queue.append(procs[idx])
        idx += 1

    while done < n:
        if not queue:
            # CPU idle — jump to the next arrival
            t = procs[idx].arrival
            while idx < n and procs[idx].arrival <= t:
                queue.append(procs[idx])
                idx += 1

        proc = queue.pop(0)
        if proc.start == -1:
            proc.start = t

        exec_time = min(quantum, proc.remaining)
        gantt.append((proc.pid, t, t + exec_time))
        t              += exec_time
        proc.remaining -= exec_time

        # Admit processes that arrived during this time slice
        while idx < n and procs[idx].arrival <= t:
            queue.append(procs[idx])
            idx += 1

        if proc.remaining == 0:
            proc.finish = t
            done += 1
        else:
            queue.append(proc)   # re-queue the unfinished process

    _compute_wt_tat(procs)
    return procs, gantt


def run_priority(processes: list, preemptive: bool, lower_is_higher: bool):
    """
    Priority Scheduling — available in both preemptive and non-preemptive modes.

    `lower_is_higher=True`  → smaller priority number = higher priority
    `lower_is_higher=False` → larger priority number = higher priority

    Non-preemptive: once selected, the process runs to completion.
    Preemptive: re-evaluated every time unit; a higher-priority arrival
                can interrupt the running process.

    Returns: (list[Process], gantt)
    """
    procs = [deepcopy(p) for p in processes]
    # pk maps a process to a sortable priority key
    pk = (lambda p: p.priority) if lower_is_higher else (lambda p: -p.priority)

    if not preemptive:
        # ── Non-preemptive ──────────────────────────────────────
        remaining, result, gantt, t = list(procs), [], [], 0

        while remaining:
            available = [p for p in remaining if p.arrival <= t]
            if not available:
                t = min(p.arrival for p in remaining)
                continue

            chosen = min(available, key=lambda p: (pk(p), p.arrival))
            remaining.remove(chosen)
            chosen.start  = t
            t            += chosen.burst
            chosen.finish = t
            gantt.append((chosen.pid, chosen.start, chosen.finish))
            result.append(chosen)

        _compute_wt_tat(result)
        return result, gantt

    else:
        # ── Preemptive ──────────────────────────────────────────
        n, t, done, gantt = len(procs), 0, 0, []

        while done < n:
            available = [p for p in procs if p.arrival <= t and p.remaining > 0]
            if not available:
                t += 1
                continue

            chosen = min(available, key=lambda p: (pk(p), p.arrival))

            if gantt and gantt[-1][0] == chosen.pid:
                gantt[-1] = (gantt[-1][0], gantt[-1][1], t + 1)
            else:
                gantt.append((chosen.pid, t, t + 1))

            if chosen.start == -1:
                chosen.start = t

            chosen.remaining -= 1
            t += 1

            if chosen.remaining == 0:
                chosen.finish = t
                done += 1

        _compute_wt_tat(procs)
        return procs, gantt


def run_priority_rr(processes: list, quantum: int, lower_is_higher: bool):
    """
    Priority + Round Robin.
    Processes are grouped by priority level. Within each priority group,
    Round Robin scheduling (with `quantum`) is applied.
    Higher-priority groups are always served before lower-priority ones.

    Returns: (list[Process], gantt)
    """
    procs    = [deepcopy(p) for p in processes]
    # Sort priority levels so the "best" level comes first
    levels   = sorted(set(p.priority for p in procs), reverse=not lower_is_higher)
    gantt, t, done, finished = [], 0, 0, set()

    while done < len(procs):
        # Find the highest-priority level that has available (arrived, unfinished) processes
        current_level = next(
            (lvl for lvl in levels
             if any(p.priority == lvl and p.pid not in finished and p.arrival <= t
                    for p in procs)),
            None,
        )

        if current_level is None:
            # No process is available yet — skip to the next arrival
            future = [p for p in procs if p.pid not in finished]
            if future:
                t = min(p.arrival for p in future)
            continue

        # Pick the first process in this priority group (FIFO within group)
        group = [p for p in procs
                 if p.priority == current_level
                 and p.pid not in finished
                 and p.arrival <= t]
        proc = group[0]

        if proc.start == -1:
            proc.start = t

        exec_time = min(quantum, proc.remaining)
        gantt.append((proc.pid, t, t + exec_time))
        t              += exec_time
        proc.remaining -= exec_time

        if proc.remaining == 0:
            proc.finish = t
            finished.add(proc.pid)
            done += 1
        else:
            # Push to back of its priority group by updating arrival time
            proc.arrival = t

    _compute_wt_tat(procs)
    return procs, gantt


# ══════════════════════════════════════════════
#  ALGORITHM ROW WIDGET
# ══════════════════════════════════════════════

class AlgoRow(tk.Frame):
    """
    One clickable radio-button row inside the Algorithm Selection panel.
    Visually highlights when its algorithm is the active selection.
    """
    def __init__(self, parent, label: str, badge: str,
                 variable: tk.StringVar, value: str, on_select):
        super().__init__(parent, bg=C["SURFACE"], cursor="hand2")
        self.columnconfigure(1, weight=1)
        self._var   = variable   # shared StringVar watched by all rows
        self._value = value      # badge code this row represents, e.g. "FCFS"
        self._cmd   = on_select

        self._radio = tk.Radiobutton(
            self, variable=variable, value=value,
            bg=C["SURFACE"], fg=C["TEXT"],
            activebackground=C["SURFACE"],
            selectcolor=C["ACCENT"],
            relief="flat", command=self._select, cursor="hand2",
        )
        self._radio.grid(row=0, column=0, padx=(6, 1), pady=2)

        self._label = tk.Label(
            self, text=label, bg=C["SURFACE"], fg=C["TEXT"],
            font=("Segoe UI", 12), cursor="hand2", anchor="w",
        )
        self._label.grid(row=0, column=1, sticky="ew")
        self._label.bind("<Button-1>", lambda _: self._select())

        self._badge = tk.Label(
            self, text=badge,
            bg=C["ACCENT_BG"], fg=C["ACCENT"],
            font=("Segoe UI", 10, "bold"), padx=4, pady=1,  # bumped from 8 → 10
        )
        self._badge.grid(row=0, column=2, padx=(2, 8))

        variable.trace_add("write", self._refresh)
        self._refresh()

    def _select(self):
        """Set the shared variable to this row's value and invoke the callback."""
        self._var.set(self._value)
        if self._cmd:
            self._cmd()

    def _refresh(self, *_):
        """Recolour this row depending on whether it is currently selected."""
        active = self._var.get() == self._value
        bg = C["ACCENT_BG"] if active else C["SURFACE"]
        fg = C["ACCENT"]    if active else C["TEXT"]
        self.configure(bg=bg)
        self._radio.configure(bg=bg, fg=fg,
                              selectcolor=C["ACCENT"],
                              activebackground=bg)
        self._label.configure(bg=bg, fg=fg,
                              font=("Segoe UI", 12,
                                    "bold" if active else "normal"))
        self._badge.configure(
            bg=C["ACCENT"] if active else C["ACCENT_BG"],
            fg=C["SURFACE"] if active else C["ACCENT"],
        )


# ══════════════════════════════════════════════
#  MAIN APPLICATION
# ══════════════════════════════════════════════

class CPUSchedulerApp(tk.Tk):
    """
    Root window that hosts all panels.

    Row 0 — Three equal panels: Algorithm | Configuration | Process Input
    Row 1 — Process Summary (65%) | Quick Stats (35%)
    Row 2 — Gantt Chart (full width, horizontally scrollable)
    """

    def __init__(self):
        super().__init__()
        self.title("CPU Scheduling Simulator")
        self.geometry("1380x780")
        self.minsize(1100, 780)
        self.state("zoomed")
        self.configure(bg=C["BG"])

        # ── Shared state variables ──────────────────────────────
        self.algo_var    = tk.StringVar(value="FCFS")
        self.quantum_var = tk.IntVar(value=2)
        self.prio_var    = tk.StringVar(value=PRIORITY_OPTIONS[0])

        self.proc_rows    : list = []  # list[dict[str, StringVar]]
        self._proc_frames : list = []  # list[tk.Frame], parallel to proc_rows

        self._last_result = None  # cached list[Process] from last run
        self._last_gantt  = None  # cached gantt from last run
        self._last_pids   = []    # PID order for consistent colour mapping

        self._setup_ttk_styles()
        self._build_titlebar()
        self._build_scrollable_main()
        self._build_row0()
        self._build_row1()
        self._build_row2()

        # Seed the process table with 3 default rows
        for _ in range(3):
            self._add_proc_row()
        self._update_quick_stats()

    # ── TTK STYLES ──────────────────────────────────────────────

    def _setup_ttk_styles(self):
        """Configure styles for Treeview and Combobox (must use ttk.Style)."""
        s = ttk.Style(self)
        s.theme_use("clam")

        s.configure("App.Treeview",
                    background=C["SURFACE"], foreground=C["TEXT"],
                    fieldbackground=C["SURFACE"], rowheight=28,
                    font=("Segoe UI", 12), borderwidth=0)
        s.configure("App.Treeview.Heading",
                    background=C["HEADER_BG"], foreground="#ffffff",
                    font=("Segoe UI", 10, "bold"), relief="flat")
        s.map("App.Treeview",
              background=[("selected", C["ACCENT_BG"])],
              foreground=[("selected", C["ACCENT"])])

        s.configure("App.TCombobox",
                    fieldbackground=C["SURFACE2"], background=C["SURFACE2"],
                    foreground=C["TEXT"], selectbackground=C["SURFACE2"],
                    selectforeground=C["TEXT"], arrowcolor=C["MUTED"])
        s.map("App.TCombobox",
              fieldbackground=[("readonly", C["SURFACE2"])],
              foreground=[("readonly", C["TEXT"])])

    # ── TITLE BAR ────────────────────────────────────────────────

    def _build_titlebar(self):
        bar = tk.Frame(self, bg=C["SURFACE"], height=46)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)

        tk.Label(bar, text="CPU Scheduling Simulator",
                 bg=C["SURFACE"], fg=C["ACCENT"],
                 font=("Segoe UI", 13, "bold")).pack(side="left", padx=18)

        # Account icon on the right
        acct = tk.Frame(bar, bg=C["SURFACE"])
        acct.pack(side="right", padx=16)

        avatar = tk.Canvas(acct, width=30, height=30,
                           bg=C["SURFACE"], highlightthickness=0)
        avatar.pack()
        avatar.create_oval(2, 2, 28, 28, fill=C["HEADER_BG"], outline="")
        avatar.create_text(15, 15, text="👤", font=("Segoe UI", 13), fill="#ffffff")

        tk.Label(acct, text="Malicdem, Jay Em B.",
                 bg=C["SURFACE"], fg=C["MUTED"],
                 font=("Segoe UI", 9)).pack()   # bumped from 7 → 9

        tk.Frame(self, bg=C["BORDER"], height=1).pack(fill="x")

    # ── SCROLLABLE MAIN AREA ─────────────────────────────────────

    def _build_scrollable_main(self):
        """Wrap all content rows in a vertically scrollable canvas."""
        self._main_canvas = tk.Canvas(self, bg=C["BG"], highlightthickness=0)
        self._main_vscr   = tk.Scrollbar(self, orient="vertical",
                                         command=self._main_canvas.yview)
        self._main_canvas.configure(yscrollcommand=self._main_vscr.set)
        self._main_vscr.pack(side="right", fill="y")
        self._main_canvas.pack(side="left", fill="both", expand=True)

        self._main_frame = tk.Frame(self._main_canvas, bg=C["BG"])
        self._main_win   = self._main_canvas.create_window(
            (0, 0), window=self._main_frame, anchor="nw")

        self._main_frame.bind("<Configure>", self._on_main_frame_configure)
        self._main_canvas.bind("<Configure>", self._on_main_canvas_configure)
        self.bind_all("<MouseWheel>", self._on_main_wheel)
        self.bind_all("<Button-4>",   self._on_main_wheel)
        self.bind_all("<Button-5>",   self._on_main_wheel)

    # ══════════════════════════════════════════
    #  ROW 0 — Algorithm | Configuration | Process Input
    # ══════════════════════════════════════════

    def _build_row0(self):
        row = tk.Frame(self._main_frame, bg=C["BG"])
        row.pack(fill="x", padx=10, pady=(8, 4))
        for col in range(3):
            row.columnconfigure(col, weight=1)
        self._build_algo_panel(row)
        self._build_config_panel(row)
        self._build_proc_panel(row)

    # ── Algorithm Selection ──────────────────────────────────────

    def _build_algo_panel(self, parent):
        card = self._card(parent, col=0, rpad=5)
        self._section_title(card, "⚙", "ALGORITHM SELECTION")
        for label, badge in ALGO_LIST:
            AlgoRow(card, label, badge,
                    self.algo_var, badge, self._on_algo_change).pack(fill="x", pady=1)
        tk.Frame(card, bg=C["SURFACE"], height=4).pack()

    # ── Configuration ────────────────────────────────────────────

    def _build_config_panel(self, parent):
        card = self._card(parent, col=1, lpad=5, rpad=5)
        self._section_title(card, "🔧", "CONFIGURATION")

        # Number of processes + Apply button
        self._cfg_label("NUMBER OF PROCESSES", card)
        self._nproc_var = tk.StringVar(value="3")
        nrow = tk.Frame(card, bg=C["SURFACE"])
        nrow.pack(fill="x", padx=10, pady=(0, 2))
        nrow.columnconfigure(0, weight=1)
        self._entry(nrow, self._nproc_var, C["SURFACE2"]
                    ).grid(row=0, column=0, sticky="ew", ipady=4)
        tk.Button(nrow, text="Apply",
                  bg=C["BTN"], fg="#ffffff", activebackground="#0a2540",
                  relief="flat", font=("Segoe UI", 10, "bold"),
                  cursor="hand2", padx=8, command=self._apply_nproc
                  ).grid(row=0, column=1, padx=(5, 0), ipady=3)

        # Time quantum — shown only for RR / PR-RR
        self._quantum_frame = tk.Frame(card, bg=C["SURFACE"])
        self._cfg_label("TIME QUANTUM (FOR RR)", self._quantum_frame)
        self._entry(self._quantum_frame, self.quantum_var, C["SURFACE2"]
                    ).pack(fill="x", padx=10, pady=(0, 2), ipady=4)

        # Priority order — shown only for priority algorithms
        self._prio_frame = tk.Frame(card, bg=C["SURFACE"])
        self._cfg_label("PRIORITY ORDER", self._prio_frame)
        ttk.Combobox(self._prio_frame, textvariable=self.prio_var,
                     values=PRIORITY_OPTIONS, state="readonly",
                     style="App.TCombobox", font=("Segoe UI", 10),
                     ).pack(fill="x", padx=10, pady=(0, 2), ipady=3)

        tk.Frame(card, bg=C["SURFACE"], height=4).pack()
        self._on_algo_change()  # sync visibility on first load

    def _apply_nproc(self):
        """Add or remove rows so the table matches the requested count (1–10)."""
        try:
            n = int(self._nproc_var.get())
        except ValueError:
            messagebox.showerror("Invalid Input", "Enter a valid integer.")
            return
        # Maximum processes capped at 10
        if not 1 <= n <= 10:
            messagebox.showerror("Invalid Input", "Number of processes must be 1–10.")
            return
        current = len(self.proc_rows)
        for _ in range(n - current):
            self._add_proc_row()
        for _ in range(current - n):
            if len(self.proc_rows) > 1:
                self._del_row(self._proc_frames[-1], self.proc_rows[-1])
        self._update_quick_stats()

    # ── Process Input ─────────────────────────────────────────────

    def _build_proc_panel(self, parent):
        """
        Process input card — header with Add/Reset buttons, column headers,
        scrollable row list, and Run Simulation button at the bottom.
        """
        card = self._card(parent, col=2, lpad=5)
        card.rowconfigure(2, weight=1)
        card.columnconfigure(0, weight=1)

        # Header: title + Add + Reset
        hdr = tk.Frame(card, bg=C["SURFACE"])
        hdr.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        hdr.columnconfigure(0, weight=1)

        tk.Label(hdr, text="📋  PROCESS INPUT DATA",
                 bg=C["SURFACE"], fg=C["ACCENT"],
                 font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")

        for col_i, (txt, cmd) in enumerate([
            ("＋ Add", self._add_proc_row),
            ("↺ Reset", self._reset_table),
        ], start=1):
            tk.Button(hdr, text=txt,
                      bg=C["BTN"], fg="#ffffff", activebackground="#0a2540",
                      relief="flat", font=("Segoe UI", 10, "bold"),
                      cursor="hand2", padx=7, pady=2, command=cmd,
                      ).grid(row=0, column=col_i, padx=(4, 0))

        tk.Frame(card, bg=C["SEP"], height=1).grid(row=0, column=0,
                                                    sticky="ew", pady=(40, 0))

        # Column header row
        thead = tk.Frame(card, bg=C["HEADER_BG"])
        thead.grid(row=1, column=0, sticky="ew")
        for ci, (txt, w) in enumerate([
            ("Process", 0), ("Burst Time", 1), ("Priority", 1),
            ("Arrival Time", 1), ("", 0)
        ]):
            thead.columnconfigure(ci, weight=w)
            tk.Label(thead, text=txt, bg=C["HEADER_BG"], fg="#ffffff",
                     font=("Segoe UI", 10, "bold"),
                     ).grid(row=0, column=ci, sticky="ew", padx=6, pady=5)

        # Scrollable body
        self._body_canvas = tk.Canvas(card, bg=C["SURFACE"], highlightthickness=0)
        self._body_canvas.grid(row=2, column=0, sticky="nsew")
        vscr = tk.Scrollbar(card, orient="vertical",
                            command=self._body_canvas.yview)
        vscr.grid(row=2, column=1, sticky="ns")
        self._body_canvas.configure(yscrollcommand=vscr.set)

        self._tbl_body = tk.Frame(self._body_canvas, bg=C["SURFACE"])
        self._tbl_win  = self._body_canvas.create_window(
            (0, 0), window=self._tbl_body, anchor="nw")
        for ci in range(5):
            self._tbl_body.columnconfigure(ci, weight=1 if 0 < ci < 4 else 0)

        self._tbl_body.bind("<Configure>", lambda e: (
            self._body_canvas.configure(
                scrollregion=self._body_canvas.bbox("all")),
            self._body_canvas.itemconfig(
                self._tbl_win, width=self._body_canvas.winfo_width()),
        ))
        self._body_canvas.bind("<Configure>", lambda e:
            self._body_canvas.itemconfig(self._tbl_win, width=e.width))

        # Run Simulation button
        tk.Frame(card, bg=C["BORDER"], height=1).grid(
            row=3, column=0, columnspan=2, sticky="ew")
        run_frame = tk.Frame(card, bg=C["SURFACE"])
        run_frame.grid(row=4, column=0, columnspan=2,
                       sticky="ew", padx=10, pady=(6, 10))
        tk.Button(run_frame, text="▶   Run Simulation",
                  bg=C["BTN"], fg="#ffffff", activebackground="#0a2540",
                  relief="flat", font=("Segoe UI", 10, "bold"),
                  cursor="hand2", pady=8, command=self._run,
                  ).pack(fill="x")

    def _add_proc_row(self, bt: str = "1", pri: str = "1", at: str = "0"):
        """Append one editable process row to the scrollable process table."""
        i     = len(self.proc_rows)
        color = PROC_COLORS[i % len(PROC_COLORS)]
        bg    = C["SURFACE"] if i % 2 == 0 else C["SURFACE2"]

        # Each row's StringVars; traced to keep Quick Stats in sync
        vs = {
            "pid":      tk.StringVar(value=f"P{i + 1}"),
            "burst":    tk.StringVar(value=bt),
            "priority": tk.StringVar(value=pri),
            "arrival":  tk.StringVar(value=at),
        }
        self.proc_rows.append(vs)

        row = tk.Frame(self._tbl_body, bg=bg)
        row.pack(fill="x")
        row.columnconfigure(0, weight=0, minsize=58)
        for ci in range(1, 4):
            row.columnconfigure(ci, weight=1)
        row.columnconfigure(4, weight=0)
        self._proc_frames.append(row)

        # PID cell — coloured dot + editable entry
        pid_cell = tk.Frame(row, bg=bg)
        pid_cell.grid(row=0, column=0, sticky="ew", padx=(6, 2), pady=3)
        tk.Label(pid_cell, text="●", fg=color, bg=bg,
                 font=("Segoe UI", 10)).pack(side="left", padx=(0, 3))
        self._entry(pid_cell, vs["pid"], bg, width=4).pack(
            side="left", fill="x", expand=True)

        # Burst / Priority / Arrival fields
        for col_i, key in [(1, "burst"), (2, "priority"), (3, "arrival")]:
            self._entry(row, vs[key], bg, width=5).grid(
                row=0, column=col_i, sticky="ew", padx=4, pady=3, ipady=2)

        # Delete button
        tk.Button(row, text="✕",
                  bg=bg, fg=C["MUTED"], relief="flat",
                  font=("Segoe UI", 10), cursor="hand2",
                  activebackground=bg,
                  command=lambda r=row, v=vs: self._del_row(r, v),
                  ).grid(row=0, column=4, padx=(2, 6), pady=3)

        for v in vs.values():
            v.trace_add("write", lambda *_: self._update_quick_stats())

        self._update_quick_stats()

    def _del_row(self, frame: tk.Frame, vs: dict):
        """Remove a single process row; at least one row must remain."""
        if len(self.proc_rows) <= 1:
            messagebox.showwarning("Cannot Delete",
                                   "At least 1 process is required.")
            return
        self.proc_rows.remove(vs)
        self._proc_frames.remove(frame)
        frame.destroy()
        self._nproc_var.set(str(len(self.proc_rows)))
        self._update_quick_stats()

    def _reset_table(self):
        """Destroy all rows and re-seed with 3 default processes."""
        for f in self._proc_frames:
            f.destroy()
        self.proc_rows.clear()
        self._proc_frames.clear()
        for _ in range(3):
            self._add_proc_row()
        self._nproc_var.set("3")

    # ══════════════════════════════════════════
    #  ROW 1 — Process Summary | Quick Stats
    # ══════════════════════════════════════════

    def _build_row1(self):
        row = tk.Frame(self._main_frame, bg=C["BG"])
        row.pack(fill="both", expand=True, padx=10, pady=(0, 4))
        row.columnconfigure(0, weight=65)
        row.columnconfigure(1, weight=35)
        row.rowconfigure(0, weight=1)
        self._build_summary_panel(row)
        self._build_quickstats_panel(row)

    # ── Process Summary ──────────────────────────────────────────

    def _build_summary_panel(self, parent):
        card = self._card(parent, col=0, rpad=5)
        card.rowconfigure(1, weight=1)
        card.columnconfigure(0, weight=1)

        shdr = tk.Frame(card, bg=C["SURFACE"])
        shdr.grid(row=0, column=0, columnspan=2,
                  sticky="ew", padx=12, pady=(10, 4))
        tk.Label(shdr, text="📋  PROCESS SUMMARY",
                 bg=C["SURFACE"], fg=C["ACCENT"],
                 font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")

        tk.Frame(card, bg=C["SEP"], height=1).grid(
            row=0, column=0, columnspan=2, sticky="ew", pady=(46, 0))

        # Results Treeview with columns for all computed metrics
        cols = ("process", "bt", "priority", "at", "wt", "tat")
        self._sum_tree = ttk.Treeview(card, columns=cols,
                                      show="headings", style="App.Treeview")
        for col, label, width in [
            ("process",  "PROCESS",         70),
            ("bt",       "BURST TIME",      80),
            ("priority", "PRIORITY",        70),
            ("at",       "ARRIVAL TIME",    85),
            ("wt",       "WAITING TIME",    85),
            ("tat",      "TURNAROUND TIME", 110),
        ]:
            self._sum_tree.heading(col, text=label)
            self._sum_tree.column(col, width=width, anchor="center", stretch=True)
        self._sum_tree.grid(row=1, column=0, sticky="nsew", padx=6, pady=(0, 8))

        vsb = ttk.Scrollbar(card, orient="vertical",
                            command=self._sum_tree.yview)
        vsb.grid(row=1, column=1, sticky="ns", pady=(0, 8))
        self._sum_tree.configure(yscrollcommand=vsb.set)

        # Footer row removed — averages are shown in the Quick Stats panel instead

    # ── Quick Stats ──────────────────────────────────────────────

    def _build_quickstats_panel(self, parent):
        """Dark navy card showing live counts and post-simulation averages."""
        QS = C["QS_BG"]
        card = self._card(parent, col=1, lpad=5)
        card.configure(bg=QS, highlightbackground=C["QS_SEP"])

        tk.Label(card, text="📈  QUICK STATS",
                 bg=QS, fg="#ffffff",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=10, pady=(8, 4))
        tk.Frame(card, bg=C["QS_SEP"], height=1).pack(fill="x", padx=8, pady=(0, 4))

        # Three summary stat rows
        for label, attr, default in [
            ("TOTAL PROCESSES",  "qs_procs", "3"),
            ("TOTAL BURST TIME", "qs_burst", "—"),
            ("ALGORITHM",        "qs_algo",  "FCFS"),
        ]:
            row = tk.Frame(card, bg=QS)
            row.pack(fill="x", padx=12, pady=3)
            row.columnconfigure(0, weight=1)
            tk.Label(row, text=label, bg=QS, fg=C["QS_MUTED"],
                     font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
            val = tk.Label(row, text=default, bg=QS, fg=C["QS_TEXT"],
                           font=("Segoe UI", 14, "bold"))
            val.grid(row=0, column=1, sticky="e")
            setattr(self, attr, val)
            tk.Frame(card, bg=C["QS_SEP"], height=1).pack(fill="x", padx=10)

        # Two mini metric cards: Avg WT and Avg TAT
        mc = tk.Frame(card, bg=QS)
        mc.pack(fill="x", padx=10, pady=(100, 8))
        mc.columnconfigure(0, weight=1)
        mc.columnconfigure(1, weight=1)
        self._avg_wt_lbl  = self._mini_metric_qs(mc, 0, "⏱",
                                                  "AVERAGE WAITING TIME",       "#f97316")
        self._avg_tat_lbl = self._mini_metric_qs(mc, 1, "🔄",
                                                  "AVERAGE TURN AROUND TIME",   "#4f8ef7")

    def _mini_metric_qs(self, parent, col: int,
                        icon: str, label: str, color: str):
        """One metric mini-card inside the Quick Stats panel."""
        card = tk.Frame(parent, bg=C["QS_CARD"],
                        highlightthickness=1, highlightbackground=C["QS_SEP"],
                        height=120)
        card.grid(row=0, column=col, sticky="nsew",
                  padx=(0 if col == 0 else 4, 0), pady=5)
        card.pack_propagate(False)

        tk.Label(card, text=f"{icon} {label}", bg=C["QS_CARD"], fg=C["QS_MUTED"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 0))  # bumped from 8 → 10

        vrow = tk.Frame(card, bg=C["QS_CARD"])
        vrow.pack(anchor="w", padx=12, pady=(4, 10))
        val_lbl = tk.Label(vrow, text="—", bg=C["QS_CARD"], fg=color,
                           font=("Segoe UI", 26, "bold"))
        val_lbl.pack(side="left")
        tk.Label(vrow, text="ms", bg=C["QS_CARD"], fg=C["QS_MUTED"],
                 font=("Segoe UI", 11)).pack(side="left", padx=(4, 0), pady=(12, 0))
        return val_lbl

    # ══════════════════════════════════════════
    #  ROW 2 — Gantt Chart
    # ══════════════════════════════════════════

    def _build_row2(self):
        # Fixed-height row — just enough to show one strip of Gantt blocks
        row = tk.Frame(self._main_frame, bg=C["BG"])
        row.pack(fill="x", expand=False, padx=10, pady=(0, 8))
        row.rowconfigure(0, weight=1)
        row.columnconfigure(0, weight=1)

        gc = self._card_full(row)
        gc.rowconfigure(2, weight=1)
        gc.columnconfigure(0, weight=1)
        self._gc = gc

        # Header: title + colour legend
        gtop = tk.Frame(gc, bg=C["SURFACE"])
        gtop.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        gtop.columnconfigure(0, weight=1)
        tk.Label(gtop, text="📊  GANTT CHART",
                 bg=C["SURFACE"], fg=C["ACCENT"],
                 font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")
        self._legend_frame = tk.Frame(gtop, bg=C["SURFACE"])
        self._legend_frame.grid(row=0, column=1, sticky="e")

        tk.Frame(gc, bg=C["SEP"], height=1).grid(row=1, column=0,
                                                  sticky="ew", padx=8, pady=(0, 2))

        # Canvas sized to fit exactly one row of Gantt blocks with time labels
        # BLOCK_H=52, Y_TOP=24, Y_BOT=76, Y_TIME=96, bottom padding=16 → 112px total
        gwrap = tk.Frame(gc, bg=C["SURFACE"])
        gwrap.grid(row=2, column=0, sticky="ew", padx=10, pady=(4, 8))
        gwrap.columnconfigure(0, weight=1)

        self._gantt_cv = tk.Canvas(gwrap, bg=C["SURFACE2"],
                                   height=112,        # tightly fits one block row
                                   highlightthickness=0)
        self._gantt_cv.grid(row=0, column=0, sticky="ew")

        hsc = tk.Scrollbar(gwrap, orient="horizontal",
                           command=self._gantt_cv.xview,
                           bg=C["BORDER"], troughcolor=C["SURFACE2"])
        hsc.grid(row=1, column=0, sticky="ew")
        self._gantt_cv.configure(xscrollcommand=hsc.set)

        self._gantt_cv.create_text(20, 50,
                                   text="Run a simulation to see the Gantt chart.",
                                   fill=C["MUTED"], font=("Segoe UI", 10), anchor="w")

    # ══════════════════════════════════════════
    #  WIDGET HELPERS
    # ══════════════════════════════════════════

    def _card(self, parent, col: int, lpad: int = 0, rpad: int = 0) -> tk.Frame:
        """White bordered card placed in grid column `col`."""
        f = tk.Frame(parent, bg=C["SURFACE"],
                     highlightthickness=1, highlightbackground=C["CARD_BORDER"])
        f.grid(row=0, column=col, sticky="nsew", padx=(lpad, rpad))
        return f

    def _card_full(self, parent) -> tk.Frame:
        """Full-width card that fills its parent row."""
        f = tk.Frame(parent, bg=C["SURFACE"],
                     highlightthickness=1, highlightbackground=C["CARD_BORDER"])
        f.grid(row=0, column=0, sticky="nsew")
        return f

    def _section_title(self, card, icon: str, title: str):
        """Section header with icon, bold title, and a separator line."""
        hdr = tk.Frame(card, bg=C["SURFACE"])
        hdr.pack(fill="x", padx=10, pady=(8, 4))
        tk.Label(hdr, text=f"{icon}  {title}",
                 bg=C["SURFACE"], fg=C["ACCENT"],
                 font=("Segoe UI", 12, "bold")).pack(side="left")
        tk.Frame(card, bg=C["SEP"], height=1).pack(fill="x", padx=8, pady=(0, 4))

    def _cfg_label(self, text: str, parent):
        """Small uppercase label above a configuration entry field."""
        tk.Label(parent, text=text, bg=C["SURFACE"], fg=C["MUTED"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=10, pady=(8, 2))

    def _entry(self, parent, var, bg: str, width: int = 0) -> tk.Entry:
        """Flat entry widget with a blue focus ring."""
        opts = dict(textvariable=var, bg=bg, fg=C["TEXT"],
                    insertbackground=C["TEXT"], relief="flat",
                    font=("Segoe UI", 12), highlightthickness=1,
                    highlightbackground=C["BORDER"], highlightcolor=C["ACCENT"])
        if width:
            opts["width"] = width
        return tk.Entry(parent, **opts)

    # ══════════════════════════════════════════
    #  EVENT HANDLERS
    # ══════════════════════════════════════════

    def _on_algo_change(self):
        """Show/hide quantum and priority fields based on selected algorithm."""
        algo      = self.algo_var.get()
        needs_q   = algo in ("RR", "PR-RR")
        needs_pri = algo in ("PR-NP", "PR-P", "PR-RR")
        if hasattr(self, "_quantum_frame"):
            (self._quantum_frame.pack if needs_q else self._quantum_frame.pack_forget)(
                **({} if not needs_q else {"fill": "x"}))
        if hasattr(self, "_prio_frame"):
            (self._prio_frame.pack if needs_pri else self._prio_frame.pack_forget)(
                **({} if not needs_pri else {"fill": "x"}))
        self._update_quick_stats()

    def _update_quick_stats(self):
        """Refresh the three live stat labels in the Quick Stats panel."""
        n        = len(self.proc_rows)
        total_bt = sum(int(r["burst"].get())
                       for r in self.proc_rows
                       if r["burst"].get().lstrip("-").isdigit())
        if hasattr(self, "qs_procs"):
            self.qs_procs.configure(text=str(n))
        if hasattr(self, "qs_burst"):
            self.qs_burst.configure(text=f"{total_bt} ms")
        if hasattr(self, "qs_algo"):
            self.qs_algo.configure(text=self.algo_var.get())

    def _on_main_frame_configure(self, event):
        self._main_canvas.configure(scrollregion=self._main_canvas.bbox("all"))

    def _on_main_canvas_configure(self, event):
        self._main_canvas.itemconfig(self._main_win, width=event.width)

    def _on_main_wheel(self, event):
        """Route scroll events to main canvas, ignoring the inner table canvas."""
        widget = event.widget
        while widget:
            if widget is getattr(self, "_body_canvas", None):
                return
            widget = getattr(widget, "master", None)
        delta = (-1 if event.num == 4 else
                  1 if event.num == 5 else
                  int(-1 * (event.delta / 120)))
        self._main_canvas.yview_scroll(delta, "units")

    # ══════════════════════════════════════════
    #  SIMULATION — parse → dispatch → render
    # ══════════════════════════════════════════

    def _run(self):
        """Parse inputs, run the chosen algorithm, and update all output panels."""
        try:
            processes = self._parse_inputs()
        except ValueError as err:
            messagebox.showerror("Input Error", str(err))
            return

        algo = self.algo_var.get()
        q    = self.quantum_var.get()
        lh   = self.prio_var.get() == PRIORITY_OPTIONS[0]

        dispatch = {
            "FCFS":  lambda: run_fcfs(processes),
            "SJF":   lambda: run_sjf(processes),
            "SRT":   lambda: run_srt(processes),
            "RR":    lambda: run_rr(processes, q),
            "PR-NP": lambda: run_priority(processes, preemptive=False, lower_is_higher=lh),
            "PR-P":  lambda: run_priority(processes, preemptive=True,  lower_is_higher=lh),
            "PR-RR": lambda: run_priority_rr(processes, q, lh),
        }

        if algo not in dispatch:
            messagebox.showerror("Error", f"Unknown algorithm: {algo}")
            return

        try:
            result, gantt = dispatch[algo]()
        except Exception as err:
            messagebox.showerror("Simulation Error", str(err))
            return

        # Cache results for potential re-render
        self._last_result = result
        self._last_gantt  = gantt
        self._last_pids   = [p.pid for p in processes]

        self._render_metrics(result)
        self._render_gantt_legend(result)
        self._render_gantt(gantt)
        self._render_summary(result)

    def _parse_inputs(self) -> list:
        """
        Read and validate all process-table entries.
        Returns a list of Process objects.
        Raises ValueError with a user-friendly message on bad input.
        """
        needs_pri = self.algo_var.get() in ("PR-NP", "PR-P", "PR-RR")
        result    = []
        for i, row in enumerate(self.proc_rows):
            pid = row["pid"].get().strip()
            if not pid:
                raise ValueError(f"Row {i+1}: PID cannot be empty.")
            try:
                at = int(row["arrival"].get())
                bt = int(row["burst"].get())
            except ValueError:
                raise ValueError(
                    f"Row {i+1} ({pid}): Arrival and Burst Time must be whole numbers.")
            if at < 0:
                raise ValueError(f"Row {i+1} ({pid}): Arrival Time cannot be negative.")
            if bt < 1:
                raise ValueError(f"Row {i+1} ({pid}): Burst Time must be ≥ 1.")
            try:
                priority = int(row["priority"].get())
            except ValueError:
                raise ValueError(f"Row {i+1} ({pid}): Priority must be a whole number.")
            result.append(Process(pid, at, bt, priority))
        return result

    # ══════════════════════════════════════════
    #  RENDER FUNCTIONS
    # ══════════════════════════════════════════

    def _render_metrics(self, result: list):
        """Update the Avg WT and Avg TAT metric cards in Quick Stats."""
        n = len(result)
        self._avg_wt_lbl.configure(
            text=f"{sum(p.waiting for p in result) / n:.2f}")
        self._avg_tat_lbl.configure(
            text=f"{sum(p.turnaround for p in result) / n:.2f}")

    def _render_gantt_legend(self, result: list):
        """
        Rebuild the coloured PID legend above the Gantt chart.
        Sorted by PID (P1, P2, …) so legend order matches summary order.
        Colour of each square is tied to the process's position in _last_pids
        so it stays consistent with the Gantt blocks.
        """
        for w in self._legend_frame.winfo_children():
            w.destroy()
        for p in sorted(result, key=_pid_sort_key):
            col = proc_color(p.pid, self._last_pids)
            tk.Label(self._legend_frame, text="■", fg=col,
                     bg=C["SURFACE"], font=("Segoe UI", 10)).pack(side="left")
            tk.Label(self._legend_frame, text=p.pid,
                     bg=C["SURFACE"], fg=C["TEXT"],
                     font=("Segoe UI", 10)).pack(side="left", padx=(0, 8))

    def _render_gantt(self, gantt: list):
        """
        Draw coloured blocks on the Gantt canvas.
        Each block shows the PID and (start–end) time range.
        Time markers appear below each block boundary.
        """
        cv = self._gantt_cv
        cv.configure(bg=C["SURFACE2"])
        cv.delete("all")

        if not gantt:
            cv.create_text(20, 50,
                           text="No data — run a simulation first.",
                           fill=C["MUTED"], font=("Segoe UI", 10), anchor="w")
            return

        BLOCK_H     = 52    # block height in pixels
        Y_TOP       = 8     # y-coordinate of block top edge (tightened for fixed-height canvas)
        Y_BOT       = Y_TOP + BLOCK_H
        Y_TIME      = Y_BOT + 14   # y-coordinate of time labels
        PX_PER_UNIT = 54    # pixels per 1 time unit
        MIN_W       = 66    # minimum block width in pixels

        x = 52
        for pid, start, end in gantt:
            duration = end - start
            width    = max(MIN_W, duration * PX_PER_UNIT)
            color    = proc_color(pid, self._last_pids)

            # Filled coloured block
            cv.create_rectangle(x, Y_TOP, x + width, Y_BOT,
                                 fill=color, outline="", width=0)
            # Subtle highlight stripe at the top edge
            cv.create_rectangle(x + 2, Y_TOP + 2, x + width - 2, Y_TOP + 8,
                                 fill=lighten_hex(color, 35), outline="", width=0)
            # Centred PID + time-range label
            cv.create_text(x + width // 2, Y_TOP + BLOCK_H // 2,
                           text=f"{pid}\n({start}–{end})",
                           fill="#ffffff", font=("Segoe UI", 9, "bold"),  # bumped from 8 → 9
                           justify="center")
            # Start-time tick label
            cv.create_text(x, Y_TIME, text=str(start),
                           fill="#03152b", font=("Segoe UI", 10, "bold"), anchor="n")  # bumped from 9 → 10
            x += width

        # Final end-time label
        cv.create_text(x, Y_TIME, text=str(gantt[-1][2]),
                       fill="#03152b", font=("Segoe UI", 10, "bold"), anchor="n")  # bumped from 9 → 10
        cv.configure(scrollregion=(0, 0, x + 40, Y_TIME + 16))

    def _render_summary(self, result: list):
        """
        Populate the Process Summary Treeview with per-process metrics.
        Rows are sorted by PID in chronological order (P1, P2, P3 …)
        so the table always reads top-to-bottom regardless of scheduling order.
        """
        self._sum_tree.delete(*self._sum_tree.get_children())

        # Sort by PID so output is always P1, P2, P3 … P10
        for i, p in enumerate(sorted(result, key=_pid_sort_key)):
            tag = "even" if i % 2 == 0 else "odd"
            self._sum_tree.insert("", "end", tags=(tag,),
                                  values=(p.pid, p.burst, p.priority,
                                          p.arrival, p.waiting, p.turnaround))
        self._sum_tree.tag_configure("even", background=C["SURFACE"])
        self._sum_tree.tag_configure("odd",  background=C["SURFACE2"])


# ══════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════

if __name__ == "__main__":
    app = CPUSchedulerApp()
    app.mainloop()