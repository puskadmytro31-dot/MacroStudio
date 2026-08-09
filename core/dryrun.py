"""
Dry-run engine: walks a parsed script and produces a human-readable,
line-by-line description of what *would* happen — without pressing any
real key or moving the real mouse.
"""

from .parser import Command, Wait, Move, Text, NoOp, Seq, Par, Repeat, RamProgram
from .estimator import estimate_seconds, format_duration


def _describe(node, indent: str = ""):
    lines = []

    if isinstance(node, Seq):
        for child in node.items:
            lines.extend(_describe(child, indent))

    elif isinstance(node, Par):
        lines.append(f"{indent}Одновременно:")
        for child in node.items:
            lines.extend(_describe(child, indent + "    "))

    elif isinstance(node, Repeat):
        lines.append(f"{indent}× {node.count} раз:")
        lines.extend(_describe(node.node, indent + "    "))

    elif isinstance(node, Wait):
        lines.append(f"{indent}Пауза {node.duration} сек")

    elif isinstance(node, Move):
        x, y = node.coords
        lines.append(f'{indent}Курсор → ({x:g}, {y:g})')

    elif isinstance(node, Text):
        lines.append(f"{indent}Текст: {', '.join(node.chars)}")

    elif isinstance(node, NoOp):
        lines.append(f"{indent}(пусто)")

    elif isinstance(node, Command):
        where = f' в точке ({node.coords[0]:g}, {node.coords[1]:g})' if node.coords else ""
        if node.mode == "hold":
            lines.append(f"{indent}{node.name} — удержание {node.amount:g} сек{where}")
        elif node.auto_seconds is not None:
            lines.append(f"{indent}{node.name} — автоклик {node.auto_seconds:g} сек{where}")
        else:
            lines.append(f"{indent}{node.name} — {int(node.amount)} нажатий{where}")

    elif isinstance(node, RamProgram):
        for i, block in enumerate(node.blocks, start=1):
            lines.append(f"{indent}ram{i}:")
            lines.extend(_describe(block, indent + "    "))

    else:
        lines.append(f"{indent}<неизвестный узел: {node!r}>")

    return lines


def dry_run(ast) -> str:
    lines = _describe(ast)
    lines.append("")
    if isinstance(ast, RamProgram):
        lines.append(f"Всего ram-блоков: {len(ast.blocks)}")
    else:
        lines.append(f"Итого: {format_duration(estimate_seconds(ast))}")
    return "\n".join(lines)
