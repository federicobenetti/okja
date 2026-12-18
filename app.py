"""Forma local production interface. Launch with `streamlit run app.py`."""
import hashlib
from datetime import datetime
from pathlib import Path

import streamlit as st

from engine import (CATALOGUE, OrderError, RenderError, find_openscad,
                    generate_batch, parse_csv, plan_orders)

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Forma | Production Studio", page_icon="F", layout="wide")
st.title("Forma | Production Studio")
st.caption("Personalised nameplates · Local production · No external services")

with st.sidebar:
    st.header("Product catalogue")
    spec = CATALOGUE["nameplate"]
    c = spec["constraints"]
    st.write("**Nameplate** · Oval or rounded rectangle")
    st.write(f"Width: {c['min_base_width']}–{c['max_base_width']} mm")
    st.write(f"Depth: {c['base_depth']} mm")
    st.write(f"Font: {c['min_font_size']}–{c['preferred_font_size']} mm")
    st.write(f"Character limit: {c['max_characters']}")
    st.caption("Font: " + spec["font"])
    st.divider()
    try:
        exe = find_openscad()
        st.success("OpenSCAD found")
        st.caption(exe)
    except RenderError as exc:
        exe = None
        st.error(str(exc))

st.subheader("1. Import orders")
st.download_button("Download sample CSV", (ROOT / "examples/orders.csv").read_bytes(),
                   "orders.csv", "text/csv")
uploaded = st.file_uploader("Upload a UTF-8 order CSV", type="csv")
if uploaded is None:
    st.session_state.pop("batch_state", None)
    st.info("Upload the sample CSV to try the complete workflow.")
    st.stop()

raw = uploaded.getvalue()
fingerprint = hashlib.sha256(raw).hexdigest()
if st.session_state.get("batch_state", {}).get("fingerprint") != fingerprint:
    orders, errors = parse_csv(raw)
    st.session_state.batch_state = {"fingerprint": fingerprint, "orders": orders,
                                    "errors": errors, "plans": None, "fit_errors": [], "zip": None}
state = st.session_state.batch_state
orders, errors = state["orders"], state["errors"]
cols = st.columns(3)
cols[0].metric("Valid CSV rows", len(orders))
cols[1].metric("Print units", sum(o.quantity for o in orders))
cols[2].metric("CSV errors", len(errors))
if errors:
    for error in errors:
        st.error(error)
    st.warning("Correct the CSV and upload it again. No partial batches are generated.")
    st.stop()

st.dataframe([{"Order": o.order_id, "Product": o.product, "Name": o.name,
               "Base": o.base_type, "Qty": o.quantity} for o in orders],
             hide_index=True, use_container_width=True)

st.subheader("2. Validate physical fit")
st.write("Measure lettering in OpenSCAD and find the largest permitted font size that fits each base.")
if st.button("Validate designs", disabled=exe is None, type="primary"):
    state.update(plans=None, fit_errors=[], zip=None)
    bar = st.progress(0.0, text="Measuring lettering")
    state["plans"], state["fit_errors"] = plan_orders(
        orders, exe, lambda i, n, msg: bar.progress((i-1)/n, text=msg))
    bar.progress(1.0, text="Validation complete")

if state["plans"] is None:
    st.stop()
if state["plans"]:
    st.dataframe([{"Order": p.order.order_id, "Name": p.order.name, "Base": p.order.base_type,
                   "Qty": p.order.quantity, "Width (mm)": p.width, "Depth (mm)": p.depth,
                   "Font (mm)": round(p.font_size, 2), "Text width (mm)": round(p.text_width, 2),
                   "Status": p.status} for p in state["plans"]], hide_index=True, use_container_width=True)
if state["fit_errors"]:
    for error in state["fit_errors"]:
        st.error(error)
    st.warning("Resolve every design error before exporting. Shorten names only with customer approval.")
    st.stop()

st.success("All orders fit within the configured design constraints.")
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
