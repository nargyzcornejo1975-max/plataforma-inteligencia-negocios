"""Exporta los CSV sintéticos a Excel, un libro de catálogos y uno de ventas diarias por año.

Los tickets (más de un millón de partidas) se entregan solo en CSV: superan el límite práctico de una hoja de Excel.
"""
import csv
import sys

from openpyxl import Workbook

from backend.app.config import ROOT

NOTE = "DATOS SINTÉTICOS: generados por software; no corresponden a ninguna empresa real."
DAILY_TEXT = {"sale_date", "branch_code", "sku", "is_stockout"}


def cell(v):
    try:
        return float(v) if "." in v else int(v)
    except ValueError:
        return v


def book():
    wb = Workbook(write_only=True)
    wb.create_sheet("LEEME").append([NOTE])
    return wb


for folder in sorted((ROOT / "data/synthetic").iterdir()):
    if not (folder / "daily_sales.csv").exists() or (len(sys.argv) > 1 and folder.name not in sys.argv[1:]):
        continue
    wb = book()
    for f in sorted(folder.glob("*.csv")):
        if f.stem == "daily_sales" or f.stem.startswith("transaction"):
            continue
        ws = wb.create_sheet(f.stem[:31])
        with open(f, encoding="utf-8", newline="") as h:
            for row in csv.reader(h):
                ws.append([cell(v) for v in row])
    wb.save(folder / f"{folder.name}_catalogos.xlsx")
    books = {}
    with open(folder / "daily_sales.csv", encoding="utf-8", newline="") as h:
        r = csv.reader(h)
        head = next(r)
        txt = [c in DAILY_TEXT for c in head]
        for row in r:
            y = row[0][:4]
            if y not in books:
                w = book()
                books[y] = (w, w.create_sheet("daily_sales"))
                books[y][1].append(head)
            books[y][1].append([v if t else float(v) for v, t in zip(row, txt)])
    for y, (w, _) in books.items():
        w.save(folder / f"{folder.name}_ventas_diarias_{y}.xlsx")
    print(folder.name, "listo")
