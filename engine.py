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
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent
CATALOGUE_PATH = ROOT / "config" / "products.json"
if not CATALOGUE_PATH.is_file():
    CATALOGUE_PATH = ROOT / "products.json"
CATALOGUE = json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))
REQUIRED = ("order_id", "product", "quantity")
MAX_CSV_BYTES = 1_000_000
MAX_SVG_BYTES = 5_000_000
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
    parameters: dict[str, object]
    quantity: int

    @property
    def name(self) -> str:
        return str(self.parameters.get("name", ""))

    @property
    def base_type(self) -> str:
        return str(self.parameters.get("base_type", ""))


@dataclass(frozen=True)
class Plan:
    order: Order
    width: float | None = None
    depth: float | None = None
    font_size: float | None = None
    text_width: float | None = None
    text_depth: float | None = None
    center_x: float = 0
    center_y: float = 0
    scale: float = 1
    status: str = "Ready"
    scad_parameters: dict[str, object] = field(default_factory=dict)
    bounds: tuple[tuple[float, ...], tuple[float, ...]] | None = None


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


def make_order(row: int, order_id: str, product: str,
               values: dict[str, object], quantity: object) -> Order:
    order_id = str(order_id).strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", order_id):
        raise OrderError("Invalid order_id (use letters, digits, _ or -)")

    product = str(product).strip().lower()
    if product not in CATALOGUE:
        raise OrderError(f"Unknown product: {product!r}")
    spec = CATALOGUE[product]

    quantity_text = str(quantity).strip()
    max_quantity = spec.get("constraints", {}).get("max_quantity", MAX_BATCH_UNITS)
    if (not re.fullmatch(r"[0-9]{1,3}", quantity_text)
            or not 1 <= int(quantity_text) <= max_quantity):
        raise OrderError(f"Quantity must be an integer from 1 to {max_quantity}")

    parameters: dict[str, object] = {}
    for key, definition in spec.get("fields", {}).items():
        label = definition.get("label", key)
        raw = values.get(key)
        required = definition.get("required", "default" not in definition)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            if required:
                raise OrderError(f"{label} is required")
            if "default" not in definition:
                continue
            raw = definition["default"]

        field_type = definition.get("type", "text")
        if field_type == "text":
            value: object = str(raw).strip()
            if definition.get("validation") == "name":
                value = clean_name(str(value), definition.get("max_length", 25))
            elif len(str(value)) > definition.get("max_length", 500):
                raise OrderError(f"{label} must be at most {definition['max_length']} characters")
            if len(str(value)) < definition.get("min_length", 0):
                raise OrderError(f"{label} must be at least {definition['min_length']} characters")
        elif field_type == "select":
            selected = str(raw).strip()
            options = definition.get("options", [])
            value = next((option for option in options
                          if str(option).casefold() == selected.casefold()), None)
            if value is None:
                raise OrderError(f"Choose a valid {label.lower()}")
        elif field_type == "number":
            try:
                value = float(raw)
            except (TypeError, ValueError) as exc:
                raise OrderError(f"{label} must be a number") from exc
            if not math.isfinite(value):
                raise OrderError(f"{label} must be a finite number")
            if "min" in definition and value < definition["min"]:
                raise OrderError(f"{label} must be at least {definition['min']}")
            if "max" in definition and value > definition["max"]:
                raise OrderError(f"{label} must be at most {definition['max']}")
        elif field_type == "integer":
            try:
                if not re.fullmatch(r"-?[0-9]+", str(raw).strip()):
                    raise ValueError
                value = int(str(raw).strip())
            except ValueError as exc:
                raise OrderError(f"{label} must be an integer") from exc
            if "min" in definition and value < definition["min"]:
                raise OrderError(f"{label} must be at least {definition['min']}")
            if "max" in definition and value > definition["max"]:
                raise OrderError(f"{label} must be at most {definition['max']}")
        elif field_type == "boolean":
            normalized = str(raw).strip().lower()
            if isinstance(raw, bool):
                value = raw
            elif normalized in {"true", "yes", "1"}:
                value = True
            elif normalized in {"false", "no", "0"}:
                value = False
            else:
                raise OrderError(f"{label} must be true or false")
        else:
            raise OrderError(f"Unsupported field type {field_type!r} for {label}")
        parameters[key] = value

    if product == "keyring":
        hole_diameter = parameters.get("hole_diameter")
        depth = parameters.get("depth")
        if (isinstance(hole_diameter, (int, float))
                and isinstance(depth, (int, float))
                and hole_diameter >= depth):
            raise OrderError("Hole diameter must be smaller than keyring depth")

    return Order(row, order_id, product, parameters, int(quantity_text))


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
                order = make_order(row, values["order_id"], values["product"], values,
                                   values["quantity"])
                orders.append(order)
            except OrderError as exc:
                errors.append(f"CSV line {row}: {exc}")
    except (UnicodeDecodeError, csv.Error) as exc:
        errors.append(f"Invalid UTF-8 CSV: {exc}")
    if not orders and not errors:
        errors.append("No orders found")
    if sum(o.quantity for o in orders) > MAX_BATCH_UNITS:
        errors.append(f"Batch exceeds {MAX_BATCH_UNITS} units; split the CSV")
    return orders, errors


def csv_template() -> bytes:
    headers = list(REQUIRED)
    for spec in CATALOGUE.values():
        for key in spec.get("fields", {}):
            if key not in headers:
                headers.append(key)
    output = io.StringIO(newline="")
    csv.writer(output).writerow(headers)
    return output.getvalue().encode("utf-8-sig")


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


def validate_svg(data: bytes) -> None:
    if not data:
        raise OrderError("SVG file is empty")
    if len(data) > MAX_SVG_BYTES:
        raise OrderError("SVG file exceeds 5 MB")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise OrderError(f"Invalid SVG XML: {exc}") from exc
    if root.tag.rsplit("}", 1)[-1].lower() != "svg":
        raise OrderError("Uploaded file is not an SVG")


def svg_preview_markup(data: bytes) -> str:
    validate_svg(data)
    root = ET.fromstring(data)
    namespace = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""
    if namespace:
        ET.register_namespace("", namespace)

    for parent in root.iter():
        for child in list(parent):
            if child.tag.rsplit("}", 1)[-1].lower() in {"script", "style", "foreignobject"}:
                parent.remove(child)
        for attribute, value in list(parent.attrib.items()):
            name = attribute.rsplit("}", 1)[-1].lower()
            normalized = value.strip().lower()
            if name.startswith("on"):
                del parent.attrib[attribute]
            elif name in {"href", "src"} and normalized and not normalized.startswith("#"):
                del parent.attrib[attribute]
            elif "url(" in normalized and "url(#" not in normalized:
                del parent.attrib[attribute]

    return ET.tostring(root, encoding="unicode")


def render_svg_stl(data: bytes, height_mm: float, scale_percent: float,
                   executable: str) -> tuple[bytes, tuple[tuple[float, ...], tuple[float, ...]]]:
    validate_svg(data)
    if not math.isfinite(height_mm) or not 0.1 <= height_mm <= 50:
        raise OrderError("Extrusion height must be between 0.1 and 50 mm")
    if not math.isfinite(scale_percent) or not 1 <= scale_percent <= 1000:
        raise OrderError("Scale must be between 1% and 1000%")

    with tempfile.TemporaryDirectory(prefix="forma_svg_") as folder:
        svg = Path(folder) / "design.svg"
        output = Path(folder) / "design.stl"
        svg.write_bytes(data)
        render(executable, ROOT / "models" / "svg_extrusion.scad",
               {"svg_path": str(svg.resolve()), "extrusion_height": height_mm,
                "scale_factor": scale_percent / 100}, output)
        return output.read_bytes(), stl_bounds(output)


def validate_build_dimensions(dimensions: tuple[float, float, float], spec: dict,
                              label: str) -> None:
    quality_checks = spec.get("quality_checks", [])
    if "printer_build_dimensions" not in quality_checks:
        return
    max_dimensions = spec.get("constraints", {}).get("max_dimensions_mm")
    if not max_dimensions:
        return
    if any(size > limit + 1e-6 for size, limit in zip(dimensions, max_dimensions)):
        raise OrderError(
            f"{label} exceeds the configured build dimensions: "
            + " × ".join(f"{limit:g} mm" for limit in max_dimensions))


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
            label = order.name or CATALOGUE[order.product].get("label", order.product)
            if progress:
                progress(i, len(orders), f"Preparing {label}")
            spec = CATALOGUE[order.product]
            try:
                renderer = spec.get("renderer")
                if renderer == "openscad":
                    scad_parameters = dict(spec.get("defaults", {}))
                    for key, definition in spec.get("fields", {}).items():
                        if definition.get("render", True) and key in order.parameters:
                            scad_key = definition.get("parameter", key)
                            if scad_key:
                                scad_parameters[scad_key] = order.parameters[key]
                    cache_key = (order.product, json.dumps(
                        scad_parameters, sort_keys=True, ensure_ascii=False))
                    if cache_key not in cache:
                        path = Path(folder) / f"model_{i}.stl"
                        render(executable, ROOT/spec["model"], scad_parameters, path)
                        cache[cache_key] = stl_bounds(path)
                    bounds = cache[cache_key]
                    lo, hi = bounds
                    dimensions = tuple(hi[axis]-lo[axis] for axis in range(3))
                    validate_build_dimensions(dimensions, spec, spec.get("label", order.product))
                    if order.product == "keyring":
                        if scad_parameters["hole_diameter"] >= scad_parameters["depth"]:
                            raise OrderError("Hole diameter must be smaller than keyring depth")
                    plans.append(Plan(
                        order, status="Ready", scad_parameters=scad_parameters,
                        bounds=bounds))
                elif renderer == "nameplate":
                    c = spec["constraints"]
                    font = order.parameters.get("font", spec["font"])
                    key = (order.product, order.name, font)
                    if key not in cache:
                        path = Path(folder) / f"text_{i}.stl"
                        render(executable, ROOT/spec["model"], {"mode": "measure", "name": order.name,
                               "font": font, "font_size": c["preferred_font_size"]}, path)
                        cache[key] = stl_bounds(path)
                    lo, hi = cache[key]
                    tw, td = hi[0]-lo[0], hi[1]-lo[1]
                    width, scale = fit_dimensions(order.base_type, tw, td, c)
                    validate_build_dimensions(
                        (width, c["base_depth"],
                         spec.get("defaults", {}).get("base_height", 0) +
                         spec.get("defaults", {}).get("text_height", 0)),
                        spec, spec.get("label", order.product))
                    plans.append(Plan(
                        order, width, c["base_depth"], c["preferred_font_size"]*scale,
                        tw*scale, td*scale, (lo[0]+hi[0])/2, (lo[1]+hi[1])/2, scale,
                        "Reduced font" if scale < 1 else "Standard font"))
                else:
                    raise OrderError(f"Unsupported renderer {renderer!r}")
            except (OrderError, RenderError) as exc:
                errors.append(f"CSV line {order.row} ({label}): {exc}")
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
                     "text_height_mm", "status", "parameters_json"])
    with tempfile.TemporaryDirectory(prefix="forma_render_") as folder, zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as archive:
        cache = {}
        for i, plan in enumerate(plans, 1):
            o = plan.order
            spec = CATALOGUE[o.product]
            renderer = spec.get("renderer")
            d = spec.get("defaults", {})
            label = o.name or spec.get("label", o.product)
            if progress:
                progress(i, len(plans), f"Rendering {label}")
            if renderer == "nameplate":
                font = o.parameters.get("font", spec["font"])
                key = (o.product, o.name, o.base_type, font)
            else:
                key = (o.product, json.dumps(
                    plan.scad_parameters, sort_keys=True, ensure_ascii=False))
            if key not in cache:
                path = Path(folder) / f"model_{i}.stl"
                if renderer == "nameplate":
                    c = spec["constraints"]
                    params = {**d, "mode": "model", "name": o.name, "base_type": o.base_type,
                              "font": o.parameters.get("font", spec["font"]), "font_size": c["preferred_font_size"],
                              "text_scale": plan.scale, "text_center": [plan.center_x, plan.center_y],
                              "base_width": plan.width, "base_depth": plan.depth,
                              "corner_radius": c["corner_radius"]}
                elif renderer == "openscad":
                    params = plan.scad_parameters
                else:
                    raise RenderError(f"Unsupported renderer {renderer!r}")
                render(executable, ROOT/spec["model"], params, path)
                bounds = stl_bounds(path)
                if renderer == "nameplate":
                    expected = (plan.width, plan.depth, d["base_height"]+d["text_height"])
                    if (any(abs((b-a)-e) > 0.05 for a, b, e in zip(*bounds, expected))
                            or abs(bounds[0][2]) > 0.05):
                        raise RenderError(f"Unexpected model dimensions for {label}")
                cache[key] = (path.read_bytes(), bounds)
            model_data, bounds = cache[key]
            for unit in range(1, o.quantity+1):
                if renderer == "nameplate":
                    filename_label = f"{slug(o.name)}_{o.base_type}"
                else:
                    filename_label = slug(o.name or o.product)
                filename = f"models/{o.row:04d}_{o.order_id}_{filename_label}_{unit:03d}.stl"
                archive.writestr(filename, model_data)
                writer.writerow([filename, o.row, o.order_id, o.product, o.name, o.base_type, unit,
                                 plan.width, plan.depth,
                                 round(plan.font_size, 2) if plan.font_size is not None else "",
                                 d.get("base_height", ""), d.get("text_height", ""), plan.status,
                                 json.dumps(o.parameters, sort_keys=True, ensure_ascii=False)])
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
