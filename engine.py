"""Local CSV -> measured, fitted OpenSCAD nameplates -> STL ZIP.

No UI dependencies. Run `python engine.py examples/orders.csv output.zip`.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent
CATALOGUE = json.loads((ROOT / "products.json").read_text(encoding="utf-8"))
REQUIRED = ("order_id", "product", "name", "base_type", "quantity")
MAX_CSV_BYTES = 1_000_000
MAX_BATCH_UNITS = 500
Progress = Callable[[int, int, str], None]


class OrderError(ValueError):
    pass


class RenderError(RuntimeError):
    pass


@dataclass(frozen=True)
class Order:
    row: int
    order_id: str
    product: str
    name: str
    base_type: str
    quantity: int


@dataclass(frozen=True)
class Plan:
    order: Order
    width: float
    depth: float
    font_size: float
    text_width: float
    text_depth: float
    center_x: float
    center_y: float
    scale: float
    status: str


def allowed_letter(c: str) -> bool:
    # Restricted to the Latin repertoire tested with Liberation Sans Bold.
    return (ord(c) <= 0x017F and unicodedata.category(c).startswith("L")
            and "LATIN" in unicodedata.name(c, ""))


def clean_name(value: str, limit: int) -> str:
    name = unicodedata.normalize("NFC", value.strip())
    if not name or len(name) > limit:
        raise OrderError(f"Name must contain 1-{limit} characters")
    if not allowed_letter(name[0]) or not allowed_letter(name[-1]):
        raise OrderError("Name must start and end with a Latin letter")
    if any(not allowed_letter(c) and c not in " -'\u2019" for c in name):
        raise OrderError("Use Latin letters, spaces, hyphens or apostrophes only")
    if re.search(r"[ '\u2019-]{2}", name):
        raise OrderError("Use single separators between name parts")
    return name


def parse_csv(data: bytes) -> tuple[list[Order], list[str]]:
    if len(data) > MAX_CSV_BYTES:
        return [], ["CSV exceeds 1 MB"]
    orders: list[Order] = []
    errors: list[str] = []
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        if reader.fieldnames is None:
            return [], ["CSV is empty"]
        headers = [h.strip() for h in reader.fieldnames]
        if len(set(headers)) != len(headers):
            return [], ["Duplicate column headers"]
        missing = set(REQUIRED) - set(headers)
        if missing:
            return [], ["Missing columns: " + ", ".join(sorted(missing))]
        reader.fieldnames = headers
        for values in reader:
            row = reader.line_num
            try:
                if None in values or any(values.get(k) is None for k in REQUIRED):
                    raise OrderError("Incorrect number of CSV fields")
                if not any((values[k] or "").strip() for k in REQUIRED):
                    continue
                order_id = values["order_id"].strip()
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", order_id):
                    raise OrderError("Invalid order_id (use letters, digits, _ or -)")
                product = values["product"].strip().lower()
                if product not in CATALOGUE:
                    raise OrderError(f"Unknown product: {product!r}")
                spec = CATALOGUE[product]
                base = values["base_type"].strip().lower()
                if base not in spec["allowed_bases"]:
                    raise OrderError("Unsupported base; choose oval or rectangle")
                name = clean_name(values["name"], spec["constraints"]["max_characters"])
                quantity = values["quantity"].strip()
                max_qty = spec["constraints"]["max_quantity"]
                if not re.fullmatch(r"[0-9]{1,3}", quantity) or not 1 <= int(quantity) <= max_qty:
                    raise OrderError(f"Quantity must be an integer from 1 to {max_qty}")
                orders.append(Order(row, order_id, product, name, base, int(quantity)))
            except OrderError as exc:
                errors.append(f"CSV line {row}: {exc}")
    except (UnicodeDecodeError, csv.Error) as exc:
        errors.append(f"Invalid UTF-8 CSV: {exc}")
    if not orders and not errors:
        errors.append("No orders found")
    if sum(o.quantity for o in orders) > MAX_BATCH_UNITS:
        errors.append(f"Batch exceeds {MAX_BATCH_UNITS} units; split the CSV")
    return orders, errors


def find_openscad() -> str:
    override = os.environ.get("OPENSCAD_PATH")
    if override:
        if Path(override).is_file():
            return str(Path(override).resolve())
        found = shutil.which(override)
        if found:
            return found
        raise RenderError("OPENSCAD_PATH does not point to an executable file")
    candidates = [shutil.which("openscad"), shutil.which("openscad.com"),
                  "/usr/bin/openscad",
                  "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD",
                  str(Path.home() / "Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD")]
    if os.name == "nt":
        for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            if os.environ.get(env):
                for exe in ("openscad.com", "openscad.exe"):
                    candidates.append(str(Path(os.environ[env]) / "OpenSCAD" / exe))
    for path in candidates:
        if path and Path(path).is_file():
            return str(path)
    raise RenderError("OpenSCAD not found. Install it or set OPENSCAD_PATH (see README).")


def render(executable: str, model: Path, params: dict, output: Path) -> None:
    # Never invoke a shell; JSON string literals safely quote SCAD parameters.
    command = [executable, "--hardwarnings", "--export-format", "binstl", "-o", str(output)]
    for key, value in params.items():
        command.extend(["-D", f"{key}={json.dumps(value, ensure_ascii=False, allow_nan=False)}"])
    command.append(str(model))
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=120,
                                cwd=ROOT, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RenderError(f"OpenSCAD could not complete: {exc}") from exc
    log = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode or re.search(r"(?im)^\s*(ERROR|WARNING):", log) or not output.is_file():
        raise RenderError(f"OpenSCAD rendering failed: {log[-1500:]}")
    stl_bounds(output)  # Checks non-empty and structurally valid binary STL.


def stl_bounds(path: Path) -> tuple[tuple[float, ...], tuple[float, ...]]:
    data = path.read_bytes()
    if len(data) < 84:
        raise RenderError("Empty or invalid STL")
    n, = struct.unpack_from("<I", data, 80)
    if not n or len(data) != 84 + n * 50:
        raise RenderError("Invalid binary STL triangle count")
    lo, hi = [math.inf]*3, [-math.inf]*3
    for triangle in struct.iter_unpack("<12fH", data[84:]):
        for i in (3, 6, 9):
            for axis in range(3):
                v = triangle[i+axis]
                if not math.isfinite(v):
                    raise RenderError("Non-finite STL geometry")
                lo[axis], hi[axis] = min(lo[axis], v), max(hi[axis], v)
    if any(b <= a for a, b in zip(lo, hi)):
        raise RenderError("Degenerate STL geometry")
    return tuple(lo), tuple(hi)


def fit_dimensions(base: str, text_width: float, text_depth: float, c: dict) -> tuple[float, float]:
    """Return (base width, text scale), maximizing text size before base size.

    Oval: all four corners of the padded text bounding box must fit inside
    the ellipse. The polygon correction accounts for the 192-sided circle.
    Rectangle: margin is at least the rounded corner radius, a conservative fit.
    """
    margin = c["margin"]
    depth = c["base_depth"]
    preferred = c["preferred_font_size"]
    minimum = c["min_font_size"]
    if base == "rectangle" and margin < c["corner_radius"]:
        raise OrderError("Rectangle margin must be at least its corner radius")
    # Try font sizes in 0.25 mm increments, including the minimum.
    sizes = [preferred - 0.25*i for i in range(math.floor((preferred-minimum)/0.25)+1)]
    if sizes[-1] > minimum + 1e-9:
        sizes.append(minimum)
    for size in sizes:
        scale = size / preferred
        x, y = text_width * scale/2 + margin, text_depth * scale/2 + margin
        if base == "oval":
            k = math.cos(math.pi / 192)  # inscribed polygon conservative bound
            remaining = k*k - (y/(depth/2))**2
            if remaining <= 0:
                continue
            required = 2*x/math.sqrt(remaining)
        elif base == "rectangle":
            if y > depth/2:
                continue
            required = 2*x
        else:
            raise OrderError("Unsupported base")
        width = max(c["min_base_width"], math.ceil(required + 0.001))
        if width <= c["max_base_width"]:
            return width, scale
    raise OrderError("Name cannot fit within the maximum base width at the minimum font size")


def plan_orders(orders: list[Order], executable: str, progress: Progress | None = None) -> tuple[list[Plan], list[str]]:
    plans, errors = [], []
    cache = {}
    with tempfile.TemporaryDirectory(prefix="forma_measure_") as folder:
        for i, order in enumerate(orders, 1):
            if progress:
                progress(i, len(orders), f"Measuring {order.name}")
            spec = CATALOGUE[order.product]
            c = spec["constraints"]
            key = (order.product, order.name)
            try:
                if key not in cache:
                    path = Path(folder) / f"text_{i}.stl"
                    render(executable, ROOT/spec["model"], {"mode": "measure", "name": order.name,
                           "font": spec["font"], "font_size": c["preferred_font_size"]}, path)
                    cache[key] = stl_bounds(path)
                lo, hi = cache[key]
                tw, td = hi[0]-lo[0], hi[1]-lo[1]
                width, scale = fit_dimensions(order.base_type, tw, td, c)
                plans.append(Plan(order, width, c["base_depth"], c["preferred_font_size"]*scale,
                                  tw*scale, td*scale, (lo[0]+hi[0])/2, (lo[1]+hi[1])/2, scale,
                                  "Reduced font" if scale < 1 else "Standard font"))
            except (OrderError, RenderError) as exc:
                errors.append(f"CSV line {order.row} ({order.name}): {exc}")
    return plans, errors


def slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:40] or "name"


def generate_batch(plans: list[Plan], executable: str, progress: Progress | None = None) -> bytes:
    if not plans or sum(p.order.quantity for p in plans) > MAX_BATCH_UNITS:
        raise OrderError("Invalid or empty production batch")
    result = io.BytesIO()
    manifest = io.StringIO(newline="")
    writer = csv.writer(manifest)
    writer.writerow(["file", "csv_line", "order_id", "product", "name", "base_type", "unit",
                     "base_width_mm", "base_depth_mm", "font_size_mm", "base_height_mm",
                     "text_height_mm", "status"])
    with tempfile.TemporaryDirectory(prefix="forma_render_") as folder, zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as archive:
        cache = {}
        for i, plan in enumerate(plans, 1):
            o = plan.order
            spec = CATALOGUE[o.product]
            c, d = spec["constraints"], spec["defaults"]
            if progress:
                progress(i, len(plans), f"Rendering {o.name}")
            key = (o.product, o.name, o.base_type)
            if key not in cache:
                path = Path(folder) / f"model_{i}.stl"
                params = {**d, "mode": "model", "name": o.name, "base_type": o.base_type,
                          "font": spec["font"], "font_size": c["preferred_font_size"],
                          "text_scale": plan.scale, "text_center": [plan.center_x, plan.center_y],
                          "base_width": plan.width, "base_depth": plan.depth, "corner_radius": c["corner_radius"]}
                render(executable, ROOT/spec["model"], params, path)
                lo, hi = stl_bounds(path)
                expected = (plan.width, plan.depth, d["base_height"]+d["text_height"])
                if any(abs((b-a)-e) > 0.05 for a,b,e in zip(lo,hi,expected)) or abs(lo[2]) > 0.05:
                    raise RenderError(f"Unexpected model dimensions for {o.name}")
                cache[key] = path.read_bytes()
            for unit in range(1, o.quantity+1):
                filename = f"models/{o.row:04d}_{o.order_id}_{slug(o.name)}_{o.base_type}_{unit:03d}.stl"
                archive.writestr(filename, cache[key])
                writer.writerow([filename, o.row, o.order_id, o.product, o.name, o.base_type, unit,
                                 plan.width, plan.depth, round(plan.font_size, 2), d["base_height"],
                                 d["text_height"], plan.status])
        archive.writestr("manifest.csv", manifest.getvalue().encode("utf-8-sig"))
    return result.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    orders, errors = parse_csv(args.csv.read_bytes())
    if errors:
        parser.exit(1, "\n".join(errors)+"\n")
    try:
        exe = find_openscad()
        plans, errors = plan_orders(orders, exe)
        if errors:
            parser.exit(1, "\n".join(errors)+"\n")
        args.output.write_bytes(generate_batch(plans, exe))
    except (OrderError, RenderError, OSError) as exc:
        parser.exit(1, str(exc)+"\n")
    print(f"Exported {sum(o.quantity for o in orders)} units to {args.output}")


if __name__ == "__main__":
    main()
