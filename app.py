"""Forma local production interface. Launch with `streamlit run app.py`."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

import streamlit as st

from engine import (CATALOGUE, OrderError, RenderError, find_openscad,
                    generate_batch, make_order, parse_csv, plan_orders,
                    render_svg_stl, slug, svg_preview_markup, csv_template)
from ui_theme import apply_theme, page_header, preview_panel

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Forma | Production Studio", page_icon="F", layout="wide")
apply_theme()
page_header("Production studio", "Forma", "Made-to-order designs, prepared with care")
workflow = st.radio(
    "Workflow", ["CSV order batch", "Custom orders", "SVG to STL"], horizontal=True)


def render_parameter_widgets(spec, key_prefix):
    values = {}
    for key, definition in spec.get("fields", {}).items():
        label = definition.get("label", key)
        widget_key = f"{key_prefix}-{spec.get('id', spec.get('label', 'product'))}-{key}"
        field_type = definition.get("type", "text")
        if field_type == "text":
            options = {"label": label, "key": widget_key,
                       "value": definition.get("default", "")}
            if "max_length" in definition:
                options["max_chars"] = definition["max_length"]
            values[key] = st.text_input(**options)
        elif field_type == "select":
            choices = definition.get("options", [])
            if not choices:
                raise ValueError(f"{label} needs at least one configured option")
            default = definition.get("default", choices[0])
            index = choices.index(default) if default in choices else 0
            values[key] = st.selectbox(label, choices, index=index, key=widget_key)
        elif field_type in {"number", "integer"}:
            is_integer = field_type == "integer"
            number_type = int if is_integer else float
            default = definition.get("default", definition.get("min", 0))
            number_options = {
                "label": label,
                "min_value": number_type(definition["min"]) if "min" in definition else None,
                "max_value": number_type(definition["max"]) if "max" in definition else None,
                "value": number_type(default),
                "step": number_type(definition.get("step", 1 if is_integer else 0.1)),
                "key": widget_key,
            }
            values[key] = st.number_input(**number_options)
        elif field_type == "boolean":
            values[key] = st.checkbox(
                label, value=bool(definition.get("default", False)), key=widget_key)
        else:
            raise ValueError(f"Unsupported field type {field_type!r} for {label}")
    return values

with st.sidebar:
    st.header("Product catalogue")
    for product, spec in CATALOGUE.items():
        st.write(f"**{spec.get('label', product)}**")
        if spec.get("description"):
            st.caption(spec["description"])
        constraints = spec.get("constraints", {})
        if {"min_base_width", "max_base_width"} <= constraints.keys():
            st.caption(
                f"Base width: {constraints['min_base_width']}–"
                f"{constraints['max_base_width']} mm")
        st.caption("Inputs: " + ", ".join(
            field.get("label", key) for key, field in spec.get("fields", {}).items()))
        if spec.get("font"):
            st.caption("Font: " + spec["font"])
    st.divider()
    try:
        exe = find_openscad()
        st.markdown("""
        <div class="forma-status">
          <strong>OpenSCAD found</strong>
        </div>
        """, unsafe_allow_html=True)
        st.caption(exe)
    except RenderError as exc:
        exe = None
        st.markdown(f"""
        <div class="forma-status forma-status-error">
          <strong>OpenSCAD unavailable</strong><br>{str(exc)}
        </div>
        """, unsafe_allow_html=True)

if workflow == "SVG to STL":
    st.subheader("Convert an SVG to STL")
    left, right = st.columns([1.05, 0.95], gap="large")
    with left:
        with st.container(border=True):
            svg_upload = st.file_uploader("Upload an SVG file", type=["svg"], key="svg_upload")
            height_col, scale_col = st.columns(2)
            height_mm = height_col.number_input(
                "Extrusion height (mm)", min_value=0.1, max_value=50.0, value=3.0, step=0.1)
            scale_percent = scale_col.number_input(
                "Scale (%)", min_value=1.0, max_value=1000.0, value=100.0, step=5.0)

    if svg_upload is None:
        st.info("Upload an SVG to create a printable model.")
        st.stop()

    svg_data = svg_upload.getvalue()
    try:
        preview = svg_preview_markup(svg_data)
    except OrderError as exc:
        st.error(str(exc))
        st.stop()
    with right:
        st.image(preview, caption=svg_upload.name, width="stretch")

    fingerprint = hashlib.sha256(
        svg_data + f"{height_mm}:{scale_percent}".encode("ascii")).hexdigest()
    svg_state = st.session_state.setdefault("svg_state", {})
    if svg_state.get("fingerprint") != fingerprint:
        svg_state.update(fingerprint=fingerprint, stl=None, bounds=None, filename=None)

    if st.button("Generate STL", disabled=exe is None, type="primary"):
        try:
            with st.spinner("Rendering SVG with OpenSCAD..."):
                svg_state["stl"], svg_state["bounds"] = render_svg_stl(
                    svg_data, height_mm, scale_percent, exe)
            svg_state["filename"] = f"{slug(Path(svg_upload.name).stem)}.stl"
        except (OrderError, RenderError, OSError) as exc:
            svg_state.update(stl=None, bounds=None, filename=None)
            st.error(str(exc))

    if svg_state.get("stl") is not None:
        lo, hi = svg_state["bounds"]
        st.success("SVG rendered successfully.")
        st.write(
            f"Model size: {hi[0] - lo[0]:.2f} × {hi[1] - lo[1]:.2f} × "
            f"{hi[2] - lo[2]:.2f} mm")
        st.download_button(
            "Download STL", svg_state["stl"], svg_state["filename"],
            "model/stl", type="primary")
        st.caption(
            "The SVG is centered and extruded as a single-color STL. "
            "SVG colors are not preserved.")
    st.stop()

if workflow == "Custom orders":
    st.subheader("1. Select & personalise")
    products = list(CATALOGUE)
    product = st.selectbox(
        "Product",
        products,
        format_func=lambda key: CATALOGUE[key].get("label", key), key="custom-product")
    spec = CATALOGUE[product]
    state = st.session_state.setdefault("custom_state", {
        "orders": [], "plans": None, "fit_errors": [], "zip": None})

    left, right = st.columns([1.05, 0.95], gap="large")
    with left:
        with st.container(border=True):
            order_id = st.text_input(
                "Order ID",
                value=f"CUSTOM-{len(state['orders']) + 1:03d}",
                key="custom-order-id")
            quantity = st.number_input(
                "Quantity", min_value=1,
                max_value=spec.get("constraints", {}).get("max_quantity", 100),
                value=1, step=1, key="custom-quantity")
            parameters = render_parameter_widgets(spec, "custom")
            add_order = st.button("Add order", type="primary", key="custom-add")
    with right:
        preview_panel(spec, parameters)
    if add_order:
        try:
            order = make_order(
                len(state["orders"]) + 1, order_id, product, parameters, quantity)
        except OrderError as exc:
            st.error(str(exc))
        else:
            state["orders"].append(order)
            state.update(plans=None, fit_errors=[], zip=None)
            st.success(f"Added {spec.get('label', product)} to the custom batch.")

    if state["orders"]:
        if st.button("Clear custom batch"):
            state.update(orders=[], plans=None, fit_errors=[], zip=None)
        orders, errors = state["orders"], []
    else:
        orders, errors = [], []
        st.markdown("""
        <div class="forma-preview" style="min-height: 120px;">
          <div class="forma-preview-detail"><strong>Ready to personalise</strong><br>Choose a template, enter its parameters, and add an order.</div>
        </div>
        """, unsafe_allow_html=True)
else:
    st.subheader("1. Import orders")
    left, right = st.columns([1.05, 0.95], gap="large")
    with left:
        with st.container(border=True):
            col_sample, col_template = st.columns(2)
            col_sample.download_button(
                "Download sample CSV", (ROOT / "examples/orders.csv").read_bytes(),
                "orders.csv", "text/csv")
            col_template.download_button(
                "Download CSV template", csv_template(), "orders_template.csv", "text/csv")
            uploaded = st.file_uploader("Upload a UTF-8 order CSV", type="csv")
    with right:
        st.markdown("""
        <div class="forma-preview">
          <div class="forma-preview-title">Bulk production</div>
          <div class="forma-preview-detail">Upload a UTF-8 CSV to add multiple products to one production batch.<br><br>The complete batch is validated before any STL files are generated.</div>
        </div>
        """, unsafe_allow_html=True)
    if uploaded is None:
        st.session_state.pop("batch_state", None)
        st.markdown("""
        <div class="forma-preview" style="min-height: 120px;">
          <div class="forma-preview-detail"><strong>Upload an order file</strong><br>Choose the sample CSV or a CSV using the generated template.</div>
        </div>
        """, unsafe_allow_html=True)
        st.stop()

    raw = uploaded.getvalue()
    fingerprint = hashlib.sha256(raw).hexdigest()
    if st.session_state.get("batch_state", {}).get("fingerprint") != fingerprint:
        orders, errors = parse_csv(raw)
        st.session_state.batch_state = {
            "fingerprint": fingerprint, "orders": orders, "errors": errors,
            "plans": None, "fit_errors": [], "zip": None}
    state = st.session_state.batch_state
    orders, errors = state["orders"], state["errors"]

cols = st.columns(3)
cols[0].metric("Order items", len(orders))
cols[1].metric("Print units", sum(o.quantity for o in orders))
cols[2].metric("CSV errors", len(errors))
if errors:
    for error in errors:
        st.error(error)
    st.warning("Correct the CSV and upload it again. No partial batches are generated.")
    st.stop()

st.dataframe([{
    "Order": o.order_id,
    "Product": CATALOGUE[o.product].get("label", o.product),
    "Parameters": json.dumps(o.parameters, ensure_ascii=False),
    "Qty": o.quantity,
} for o in orders],
             hide_index=True, width="stretch")

st.subheader("2. Validate designs")
st.write("Check every order's parameters and verify that its template renders valid geometry.")
if st.button("Validate designs", disabled=exe is None, type="primary"):
    state.update(plans=None, fit_errors=[], zip=None)
    bar = st.progress(0.0, text="Preparing designs")
    state["plans"], state["fit_errors"] = plan_orders(
        orders, exe, lambda i, n, msg: bar.progress((i-1)/n, text=msg))
    bar.progress(1.0, text="Validation complete")

if state["plans"] is None:
    st.stop()
if state["plans"]:
    plan_rows = []
    for plan in state["plans"]:
        row = {
            "Order": plan.order.order_id,
            "Product": CATALOGUE[plan.order.product].get("label", plan.order.product),
            "Qty": plan.order.quantity,
            "Status": plan.status,
        }
        if plan.bounds:
            lo, hi = plan.bounds
            row["Model size (mm)"] = " × ".join(
                f"{end - start:.2f}" for start, end in zip(lo, hi))
        if plan.width is not None:
            row.update({
                "Base width (mm)": plan.width,
                "Base depth (mm)": plan.depth,
                "Font (mm)": round(plan.font_size, 2),
                "Text width (mm)": round(plan.text_width, 2),
            })
        plan_rows.append(row)
    st.dataframe(plan_rows, hide_index=True, width="stretch")
if state["fit_errors"]:
    for error in state["fit_errors"]:
        st.error(error)
    st.warning("Resolve every design or rendering error before exporting.")
    st.stop()

st.success("All orders passed validation.")
st.subheader("3. Generate production batch")
st.caption("Exports one STL per ordered unit, plus a manifest. Colour assignment, plate arrangement and slicing remain in Bambu Studio.")
if st.button("Generate STL batch", disabled=exe is None, type="primary"):
    state["zip"] = None
    bar = st.progress(0.0, text="Rendering models")
    try:
        state["zip"] = generate_batch(state["plans"], exe,
            lambda i, n, msg: bar.progress((i-1)/n, text=msg))
        state["filename"] = f"forma_batch_{datetime.now():%Y%m%d_%H%M%S}.zip"
        bar.progress(1.0, text="Batch ready")
    except (RenderError, OrderError, OSError) as exc:
        bar.empty()
        st.error(str(exc))
if state["zip"] is not None:
    st.download_button("Download production ZIP", state["zip"], state["filename"], "application/zip", type="primary")
    st.info("Extract the ZIP, import the STL files into Bambu Studio, arrange the plates, assign filament and review the sliced preview before printing.")
