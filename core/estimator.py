"""
Estimate how long a parsed script will take to run — without executing
anything. Mirrors the executor's timing model exactly.
"""

from .parser import Command, Wait, Move, Text, NoOp, Seq, Par, Repeat, RamProgram
from .timing import TAP_GAP


def estimate_seconds(node, click_gap=None, action_gap=None) -> float:
    gap = TAP_GAP if action_gap is None else action_gap

    def gap_for(name):
        if click_gap is not None:
            return click_gap
        return TAP_GAP

    if isinstance(node, Seq):
        n = len(node.items)
        total = sum(estimate_seconds(c, click_gap, action_gap) for c in node.items)
        if n > 1:
            total += gap * (n - 1)  # matches the executor's auto-gap
        return total
    if isinstance(node, Par):
        return max((estimate_seconds(c, click_gap, action_gap) for c in node.items), default=0.0)
    if isinstance(node, Repeat):
        per = estimate_seconds(node.node, click_gap, action_gap)
        total = node.count * per
        if node.gap > 0:
            total += node.gap * (node.count - 1)
        return total
    if isinstance(node, Wait):
        return max(node.duration, 0.0)
    if isinstance(node, Move):
        return 0.0
    if isinstance(node, Text):
        return 0.0
    if isinstance(node, NoOp):
        return 0.0
    if isinstance(node, Command):
        if node.mode == "hold":
            return max(node.amount, 0.0)
        if node.auto_seconds is not None:
            return max(node.auto_seconds, 0.0)
        count = int(node.amount)
        return max(count - 1, 0) * gap_for(node.name.upper())
    if isinstance(node, RamProgram):
        return sum(estimate_seconds(b, click_gap, action_gap) for b in node.blocks)
    return 0.0


def format_duration(seconds: float) -> str:
    if seconds < 1:
        return f"~{seconds * 1000:.0f} мс"
    if seconds < 60:
        return f"~{seconds:.1f} сек"
    if seconds < 3600:
        minutes = int(seconds // 60)
        secs = seconds - minutes * 60
        return f"~{minutes} мин {secs:.0f} сек"
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    return f"~{hours} ч {minutes} мин"
