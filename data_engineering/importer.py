"""Importación de Excel y CSV: lectura -> mapeo -> validación -> carga idempotente (upsert por llave natural)."""
import csv
import io
import json
import re
import unicodedata
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

MAX_ROWS = 200_000
CENT = Decimal("0.01")
# campo: (etiqueta, tipo, obligatorio, sinónimos)
ENTITIES = {
    "daily_sales": {"label": "Ventas diarias", "key": ("branch_code", "sku", "sale_date"), "fields": {
        "sale_date": ("Fecha", "date", True, ["fecha", "date", "dia", "fecha venta"]),
        "branch_code": ("Código de sucursal", "text", True, ["sucursal", "branch", "tienda", "store", "codigo sucursal"]),
        "sku": ("SKU", "text", True, ["producto", "codigo", "product", "codigo producto", "clave"]),
        "units_sold": ("Unidades vendidas", "qty", True, ["unidades", "cantidad", "units", "quantity", "qty"]),
        "gross_sales": ("Venta bruta", "money", True, ["venta bruta", "importe", "ventas", "sales", "monto"]),
        "discount_amount": ("Descuento", "money", False, ["descuento", "descuentos", "discount"]),
        "returns_amount": ("Devoluciones ($)", "money", False, ["devoluciones", "returns"]),
        "units_returned": ("Unidades devueltas", "qty", False, ["unidades devueltas"]),
        "cost_of_sales": ("Costo de ventas", "money", False, ["costo", "cost", "costo de ventas"]),
        "waste_units": ("Merma (unidades)", "qty", False, ["merma", "waste"]),
        "closing_stock": ("Inventario final", "qty", False, ["inventario final", "stock", "existencia"])}},
    "sales_targets": {"label": "Metas mensuales", "key": ("branch_code", "month"), "fields": {
        "month": ("Mes", "date", True, ["mes", "fecha", "month"]),
        "branch_code": ("Código de sucursal", "text", True, ["sucursal", "branch", "tienda"]),
        "amount": ("Meta", "money", True, ["meta", "objetivo", "target", "monto"])}},
    "inventory": {"label": "Inventario actual", "key": ("branch_code", "sku"), "fields": {
        "branch_code": ("Código de sucursal", "text", True, ["sucursal", "branch", "tienda"]),
        "sku": ("SKU", "text", True, ["producto", "codigo", "clave"]),
        "on_hand": ("Existencia", "qty", True, ["existencia", "inventario", "stock", "cantidad"]),
        "counted_on": ("Fecha de conteo", "date", True, ["fecha", "fecha conteo", "date"])}},
}


class ImportError_(ValueError):
    pass


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def read_table(name: str, data: bytes) -> tuple[list[str], list[list]]:
    ext = name.lower().rsplit(".", 1)[-1]
    if ext == "csv":
        for enc in ("utf-8-sig", "cp1252"):
            try:
                txt = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ImportError_("Codificación de texto no reconocida")
        if "\x00" in txt:
            raise ImportError_("El archivo no es un CSV válido")
        first = txt.split("\n", 1)[0]
        table = list(csv.reader(io.StringIO(txt), delimiter=max(",;\t|", key=first.count)))
    elif ext == "xlsx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > 400 * 1024 * 1024:     # bomba zip
                    raise ImportError_("El archivo descomprimido es demasiado grande")
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except (zipfile.BadZipFile, KeyError, OSError) as e:
            raise ImportError_("El archivo no es un Excel válido") from e
        ws = next((w for w in wb.worksheets if w.title.upper() != "LEEME"), wb.worksheets[0])
        table = []
        for r in ws.iter_rows(values_only=True):
            table.append(list(r))
            if len(table) > MAX_ROWS + 1:
                break
    else:
        raise ImportError_("Solo se admiten archivos .csv y .xlsx")
    table = [r for r in table if any(v not in (None, "") for v in r)]
    if len(table) < 2:
        raise ImportError_("El archivo no contiene registros")
    if len(table) - 1 > MAX_ROWS:
        raise ImportError_(f"Máximo {MAX_ROWS:,} registros por archivo; divídalo")
    head = [str(v).strip() if v not in (None, "") else f"Columna {i + 1}" for i, v in enumerate(table[0])]
    if len(set(head)) != len(head):
        raise ImportError_("Hay encabezados repetidos")
    return head, [r + [None] * (len(head) - len(r)) for r in table[1:]]


def template(entity: str, branches: list[dict], products: list[dict]) -> bytes:
    """Hoja «Datos» para llenar y hoja «LEEME», que read_table omite, con instrucciones y códigos."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    fields, wb = ENTITIES[entity]["fields"], Workbook()
    ws, bold, dark = wb.active, Font(bold=True), PatternFill("solid", fgColor="161616")
    ws.title = "Datos"
    ws.append([x[0] for x in fields.values()])
    for i, (kind, req) in enumerate(((x[1], x[2]) for x in fields.values()), 1):
        c = ws.cell(1, i)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), dark if req else PatternFill("solid", fgColor="767676")
        ws.column_dimensions[get_column_letter(i)].width = max(16, len(c.value) + 4)
        if kind == "date":
            for r in range(2, 502):
                ws.cell(r, i).number_format = "yyyy-mm-dd"
    ws.freeze_panes = "A2"
    info = wb.create_sheet("LEEME")
    for t in ("Cómo llenar esta plantilla", "Escriba sus registros en la hoja Datos, uno por fila, sin cambiar los encabezados.",
              "Los encabezados negros son obligatorios; los grises, opcionales.", "Las fechas van como 2026-12-31. En metas, use el primer día del mes.",
              "Use los códigos de abajo tal como aparecen. Al subir el archivo podrá revisar los errores antes de guardar.", None):
        info.append([t])
    info.append(["Código de sucursal", "Sucursal", None, "SKU", "Producto"])
    neutral = lambda v: "'" + v if v[:1] in ("=", "+", "-", "@") else v
    for i in range(max(len(branches), len(products))):
        b, p = (x[i] if i < len(x) else {} for x in (branches, products))
        info.append([neutral(v) if v else None for v in (b.get("code"), b.get("name"), None, p.get("sku"), p.get("name"))])
    info["A1"].font = Font(bold=True, size=14)
    for c in info[7]:
        c.font = bold
    for k, w in zip("ABCDE", (22, 28, 4, 16, 34)):
        info.column_dimensions[k].width = w
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def suggest_mapping(entity: str, head: list[str]) -> dict[str, str | None]:
    n, out, used = {norm(h): h for h in head}, {}, set()
    for f, (label, _, _, syn) in ENTITIES[entity]["fields"].items():
        out[f] = next((n[k] for k in map(norm, [f, label, *syn]) if k in n and n[k] not in used), None)
        used.add(out[f])
    return out


def parse(v, kind: str):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if kind == "text":
        return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip()
    if kind == "date":
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, date):
            return v
        for f in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y-%m"):
            try:
                return datetime.strptime(str(v).strip(), f).date()
            except ValueError:
                pass
        raise ValueError("fecha no válida (use AAAA-MM-DD o DD/MM/AAAA)")
    s = str(v).strip().replace("$", "").replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    try:
        d = Decimal(s)
    except InvalidOperation:
        raise ValueError("número no válido") from None
    if not d.is_finite() or abs(d) >= Decimal("1e11"):
        raise ValueError("número fuera de rango")
    if d < 0:
        raise ValueError("no puede ser negativo")
    return d.quantize(CENT if kind == "money" else Decimal("0.001"))


def validate(db: Session, entity: str, head: list[str], table: list[list], mapping: dict, today: date) -> dict:
    """Devuelve registros válidos, errores por fila y reporte de calidad. No escribe nada."""
    spec = ENTITIES[entity]
    fields = spec["fields"]
    missing = [fields[f][0] for f in fields if fields[f][2] and not mapping.get(f)]
    if missing:
        raise ImportError_(f"Faltan columnas obligatorias: {', '.join(missing)}")
    bad = [c for f, c in mapping.items() if f not in fields or (c and c not in head)]
    if bad:
        raise ImportError_(f"Mapeo no válido: {', '.join(map(str, bad))}")
    cols = {f: head.index(c) for f, c in mapping.items() if c}
    ref = {"branch_code": dict(db.execute(text("SELECT code, id FROM branches WHERE is_active")).all()),
           "sku": dict(db.execute(text("SELECT sku, id FROM products WHERE is_active")).all())}
    good, errors, seen = [], [], {}
    blanks, dup_same, dup_conf, rejected = dict.fromkeys(cols, 0), 0, 0, 0
    for i, r in enumerate(table, start=2):
        rec, errs = {}, []
        for f, c in cols.items():
            label, kind, req, _ = fields[f]
            try:
                rec[f] = parse(r[c], kind)
            except ValueError as e:
                errs.append((label, str(e), r[c]))
                continue
            if rec[f] is None:
                blanks[f] += 1
                if req:
                    errs.append((label, "dato obligatorio vacío", None))
            elif f in ref and rec[f] not in ref[f]:
                errs.append((label, "no existe en el catálogo", rec[f]))
        if entity == "daily_sales" and not errs:
            for f in ("discount_amount", "returns_amount", "units_returned", "waste_units"):
                rec[f] = rec.get(f) or Decimal(0)
            rec["net_sales"] = rec["gross_sales"] - rec["discount_amount"] - rec["returns_amount"]
            if rec["sale_date"] > today:
                errs.append(("Fecha", "posterior a hoy", str(rec["sale_date"])))
            if rec["discount_amount"] > rec["gross_sales"]:
                errs.append(("Descuento", "mayor que la venta bruta", str(rec["discount_amount"])))
        if entity == "sales_targets" and not errs:
            rec["month"] = rec["month"].replace(day=1)
        if not errs:
            k = tuple(rec[f] for f in spec["key"])
            if k in seen:
                if good[seen[k]] == rec:
                    dup_same += 1
                    continue
                dup_conf += 1
                errs.append(("Registro", "llave repetida con valores distintos en el archivo", " / ".join(map(str, k))))
            else:
                seen[k] = len(good)
                good.append(rec)
        if errs:
            rejected += 1
            if len(errors) < 500:
                errors += [{"row": i, "field": a, "error": b, "value": None if v is None else str(v)[:80]} for a, b, v in errs]
    for rec in good:
        rec["branch_id"] = ref["branch_code"][rec.pop("branch_code")]
        if "sku" in rec:
            rec["product_id"] = ref["sku"][rec.pop("sku")]
    n = len(table)
    q = {"completeness_pct": {fields[f][0]: round(100 * (1 - b / n), 1) for f, b in blanks.items()},
         "exact_duplicates": dup_same, "conflicting_duplicates": dup_conf, "valid_pct": round(100 * (len(good) + dup_same) / n, 1)}
    if entity == "daily_sales" and good:
        ds = [g["sale_date"] for g in good]
        q |= {"date_from": str(min(ds)), "date_to": str(max(ds)), "days_without_data": (max(ds) - min(ds)).days + 1 - len(set(ds)),
              "net_sales_total": str(sum(g["net_sales"] for g in good))}
    return {"records": good, "errors": errors, "rejected": rejected, "quality": q}


def load(db: Session, company_id: int, entity: str, recs: list[dict]) -> tuple[int, int]:
    """Inserta o actualiza por llave natural: repetir el mismo archivo no duplica ventas. Devuelve (nuevas, actualizadas)."""
    if not recs:
        return 0, 0
    key = {"daily_sales": ["branch_id", "product_id", "sale_date"], "sales_targets": ["branch_id", "month"], "inventory": ["branch_id", "product_id"]}[entity]
    cols = sorted({k for r in recs for k in r})       # nombres propios del código, nunca del archivo
    if entity == "daily_sales" and "closing_stock" in cols:
        cols.append("is_stockout")
        for r in recs:
            r["is_stockout"] = r.get("closing_stock") is not None and r["closing_stock"] == 0 and r["units_sold"] > 0
    upd = ", ".join(f"{c}=excluded.{c}" for c in cols if c not in key)
    # Un conteo de inventario más antiguo que el registrado no lo reemplaza.
    cond = " WHERE inventory.counted_on <= excluded.counted_on" if entity == "inventory" else ""
    sql = text(f"""INSERT INTO {entity} (company_id, {', '.join(cols)}) SELECT :c, {', '.join('r.' + c for c in cols)}
        FROM jsonb_populate_recordset(NULL::{entity}, CAST(:j AS jsonb)) r
        ON CONFLICT (company_id, {', '.join(key)}) DO UPDATE SET {upd}, updated_at=now(){cond} RETURNING (xmax = 0) AS ins""")

    ins = upd_n = 0
    for i in range(0, len(recs), 5000):
        res = db.execute(sql, dict(c=company_id, j=json.dumps(recs[i:i + 5000], default=str))).scalars().all()
        ins, upd_n = ins + sum(res), upd_n + len(res) - sum(res)
    return ins, upd_n
