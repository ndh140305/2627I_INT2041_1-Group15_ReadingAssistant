"""Interactive terminal helper for quick difficulty labelling of CSV sheets.

Zero external dependencies — runs directly with system ``python3``.
Reads and writes UTF-8 with BOM (``utf-8-sig``), skips rows that already have
a ``label`` or ``notes``, and saves atomically after every single keypress.

Usage (from repo root):
    python3 backend/scripts/quick_label.py
    python3 backend/scripts/quick_label.py --file data/labels/labels_voa_draft.csv
"""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import sys
import textwrap
from pathlib import Path

try:
    import termios
    import tty
except ImportError:  # Windows fallback
    termios = None  # type: ignore[assignment]
    tty = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "data" / "labels" / "labels_voa_draft.csv"

BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
RESET = "\033[0m"


def read_key(prompt: str) -> str:
    """Read a single keypress on TTY (no Enter needed); fallback to input()."""
    sys.stdout.write(prompt)
    sys.stdout.flush()
    if termios is not None and tty is not None and sys.stdin.isatty():
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        if ch in ("\x03", "\x04"):  # Ctrl+C / Ctrl+D
            return "q"
        sys.stdout.write(ch + "\n")
        sys.stdout.flush()
        return ch.lower()
    raw = input().strip().lower()
    return raw[:1] if raw else ""


def load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    return fieldnames, rows


def save_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    """Write atomically with UTF-8 BOM so a crash/Ctrl+C never corrupts the file."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def is_done(row: dict[str, str]) -> bool:
    return bool((row.get("label") or "").strip() or (row.get("notes") or "").strip())


def count_stats(rows: list[dict[str, str]]) -> dict[str, int]:
    stats = {"done": 0, "1": 0, "2": 0, "3": 0, "non_prose": 0}
    for row in rows:
        label = (row.get("label") or "").strip()
        notes = (row.get("notes") or "").strip()
        if label or notes:
            stats["done"] += 1
        if label in ("1", "2", "3"):
            stats[label] += 1
        elif notes == "khong_phai_van_xuoi":
            stats["non_prose"] += 1
    return stats


def render_paragraph(idx: int, total: int, row: dict[str, str], stats: dict[str, int]) -> None:
    width = min(88, max(60, shutil.get_terminal_size((84, 24)).columns - 4))
    bar = "─" * width
    if sys.stdout.isatty():
        sys.stdout.write("\033[2J\033[H")
    remaining = total - stats["done"]
    print(f"{BOLD}{CYAN}Quick Label — VOA Difficulty Rubric (D-27){RESET}")
    print(
        f"{DIM}Tiến độ: {stats['done']}/{total} (còn {remaining})  |  "
        f"1-Dễ: {stats['1']} · 2-Vừa: {stats['2']} · 3-Khó: {stats['3']} · "
        f"0-Khác: {stats['non_prose']}{RESET}"
    )
    print(bar)
    print(f"{BOLD}Đoạn #{idx + 1}/{total}   ID: {CYAN}{row.get('paragraph_id', '')}{RESET}")
    print(bar)
    print()
    wrapped = textwrap.fill((row.get("text") or "").strip(), width=width)
    print(wrapped)
    print()
    print(bar)
    print(
        f"  {GREEN}[1]{RESET} Dễ (easy)   "
        f"{YELLOW}[2]{RESET} Vừa (medium)   "
        f"{RED}[3]{RESET} Khó (hard)   "
        f"{DIM}[0]{RESET} Không phải văn xuôi   "
        f"{DIM}[u]{RESET} Hoàn tác   "
        f"{DIM}[q]{RESET} Lưu & thoát"
    )
    print(bar)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Interactive terminal labelling tool for CSV")
    parser.add_argument("--file", type=Path, default=DEFAULT_CSV, help="path to CSV file")
    args = parser.parse_args(argv)

    if not args.file.exists():
        print(f"Không tìm thấy file: {args.file}", file=sys.stderr)
        return 1

    fieldnames, rows = load_csv(args.file)
    total = len(rows)
    history: list[tuple[int, str, str]] = []

    idx = 0
    while idx < total:
        if is_done(rows[idx]):
            idx += 1
            continue

        stats = count_stats(rows)
        render_paragraph(idx, total, rows[idx], stats)

        while True:
            key = read_key("Chọn phím [1/2/3/0/u/q]: ")
            if key in ("1", "2", "3", "0", "u", "q"):
                break
            print("Phím không hợp lệ. Chỉ nhập 1, 2, 3, 0, u hoặc q.")

        if key == "q":
            save_csv(args.file, fieldnames, rows)
            final = count_stats(rows)
            print(
                f"\nĐã lưu vào {args.file}. "
                f"Tổng đã gán: {final['done']}/{total} "
                f"(1={final['1']}, 2={final['2']}, 3={final['3']}, khác={final['non_prose']})."
            )
            return 0

        if key == "u":
            if not history:
                print("Chưa có thao tác nào trong phiên này để hoàn tác.")
                continue
            prev_idx, prev_label, prev_notes = history.pop()
            rows[prev_idx]["label"] = prev_label
            rows[prev_idx]["notes"] = prev_notes
            save_csv(args.file, fieldnames, rows)
            idx = prev_idx
            continue

        prev_label = rows[idx].get("label", "")
        prev_notes = rows[idx].get("notes", "")
        history.append((idx, prev_label, prev_notes))

        if key == "0":
            rows[idx]["label"] = ""
            rows[idx]["notes"] = "khong_phai_van_xuoi"
        else:
            rows[idx]["label"] = key
            if key == "3":
                note = input("Ghi chú lý do mức 3 (Enter để bỏ qua): ").strip()
                if note:
                    rows[idx]["notes"] = note

        save_csv(args.file, fieldnames, rows)
        idx += 1

    final = count_stats(rows)
    print(
        f"\n{GREEN}Hoàn thành toàn bộ {final['done']}/{total} đoạn trong {args.file}!{RESET}\n"
        f"Thống kê: 1-Dễ={final['1']} · 2-Vừa={final['2']} · 3-Khó={final['3']} · "
        f"Không phải văn xuôi={final['non_prose']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
