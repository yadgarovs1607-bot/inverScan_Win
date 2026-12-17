"""Константы терминала, столбцы таблицы, форматирование и парсер буфера обмена Excel."""

from typing import Any, List, Tuple

import core_engine

APP_VERSION = "1.1.0"
SINGLE_INSTANCE_KEY = "InverScan_SingleInstance_v2"

DEPARTMENTS = [
    "FMCG",
    "Игрушки + Канцтовары",
    "Одежда и обувь",
    "Все отделы",
]

LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)]

COL_NUM = 0
COL_LOC = 1
COL_ART = 2
COL_BC = 3
COL_QTY = 4
COL_NAME = 5
COL_DEPT = 6
COL_TYPE = 7
COL_LSP = 8
COL_STATUS = 9

EXCEL_COLS = (COL_BC, COL_QTY)
SPACER_ROWS = 3


def fmt_qty(val: Any) -> str:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return "0"
    if abs(f - round(f)) < 1e-6:
        return str(int(round(f)))
    return f"{f:.3f}".rstrip("0").rstrip(".")


def fmt_money(val: Any) -> str:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return "0"
    if f == 0:
        return "0"
    return f"{f:,.0f}".replace(",", " ")


def parse_clipboard_pairs(text: str) -> List[Tuple[str, float]]:
    """Парсит 1 столбец штрихкодов или 2 столбца (Штрихкод TAB Кол-во) из Excel."""
    pairs: List[Tuple[str, float]] = []
    if not text:
        return pairs
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if "\t" in line:
            parts = [p.strip() for p in line.split("\t") if p.strip() != ""]
        elif ";" in line:
            parts = [p.strip() for p in line.split(";") if p.strip() != ""]
        else:
            parts = line.split()
        if not parts:
            continue
        bc = parts[0].strip()
        low = bc.lower()
        if low in ("штрихкод", "barcode", "shtrix", "код", "артикул"):
            continue
        qty = 1.0
        if len(parts) >= 2:
            q = core_engine.to_float(parts[1], 1.0)
            if q > 0:
                qty = q
        pairs.append((bc, qty))
    return pairs
