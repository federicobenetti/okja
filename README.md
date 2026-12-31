# Forma | Production Studio

Local, CSV-driven production of personalised 3D-printed nameplates. Version 0.1.

## Quick start (one-time setup)

Install:

1. Python 3.11 or 3.12 (recommended) from https://www.python.org/downloads/ . On Windows enable the PATH option if offered.
2. OpenSCAD 2021.01 or newer from https://openscad.org/downloads.html . Use the normal installation location.
3. Bambu Studio from https://bambulab.com/en/download/studio .
4. Confirm that OpenSCAD has **Liberation Sans Bold** (Help > Font List, or the font list in your version). If missing, install Liberation Sans from your OS/font provider and restart OpenSCAD. No fonts are bundled. Font substitution can affect appearance and glyph coverage.

Extract this repository into a normal writable folder. Keep all its files together.

The Debian-based development container installs OpenSCAD and Liberation Sans automatically when the container is created. If you have already opened the container, rebuild it to apply the updated setup.

## Streamlit Community Cloud

The repository includes `packages.txt`, which asks Streamlit Community Cloud to install `openscad` and `fonts-liberation` at the system level. Commit this file and reboot or redeploy the app after changing it. The OpenSCAD executable should then be available as `/usr/bin/openscad`, so `OPENSCAD_PATH` is normally unnecessary.

If Community Cloud rebuilds successfully but the app still reports OpenSCAD as missing, inspect the deployment logs for `apt-get`/package installation errors and verify that OpenSCAD is not blocked by the host image. Community Cloud cannot use an executable installed only on your local computer.

### Launch without an IDE

- **Windows:** double-click `run.bat`.
- **macOS:** double-click `run.command`. The first time, macOS may require approval to open a downloaded script. If it is not executable, run `chmod +x run.command` in Terminal from the repository folder, then double-click it. Install Python first.
- **Linux:** use `bash run.command` in the repository folder.

The launcher creates a local `.venv`, installs Streamlit on first use (internet required), and opens your default browser at a local address, normally http://localhost:8501. Subsequent launches reuse the environment. Leave the launcher window open while using the app; close it or press Ctrl+C to stop the server. The app binds only to `127.0.0.1` and disables Streamlit usage statistics.

The app checks the OpenSCAD executable on `PATH` and common installation locations, including `/usr/bin/openscad` on Linux. If it is installed elsewhere, set `OPENSCAD_PATH` to the executable, not its folder. Example macOS/Linux:

```bash
export OPENSCAD_PATH='/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD'
bash run.command
```

Windows (PowerShell, in the repo):

```powershell
$env:OPENSCAD_PATH = 'C:\Program Files\OpenSCAD\openscad.com'
.\run.bat
```

Use the executable that actually exists on your machine (`openscad.exe` is another possibility on Windows). If the browser does not open, use the address shown in the launcher window.

## Daily workflow

1. Open the launcher.
2. Download the sample CSV or upload your own UTF-8, comma-separated CSV.
3. Review order rows and validation errors.
4. Click **Validate designs**. OpenSCAD renders the lettering and Python computes its actual dimensions, including accents and descenders.
5. Review the fitted base and font sizes. If a row fails, correct the order with customer approval and upload again. The app blocks the entire batch on any error to avoid silently missing orders.
6. Click **Generate STL batch**, then **Download production ZIP**.
7. Extract the production ZIP. Import its `models/*.stl` files into Bambu Studio as separate objects (not parts of one object). Each physical unit gets a separate STL; the manifest maps files to the order IDs. Arrange objects onto plates and add plates as needed.
8. Select the A1 printer profile, nozzle and filament. For the default design, the base ends at Z=2 mm and the lettering ends at Z=4 mm. For a two-colour print, use the sliced layer preview to insert a filament change at the base-to-letter transition. Verify the preview and actual layer height; the SCAD preview colours do not carry through STL. Group compatible colour combinations by plate. Print a single prototype first.

**Important:** The exported STL files contain geometry in millimetres, not sliced G-code or a Bambu Studio project. Automatic plate layout, AMS colour assignment, slicing and print submission are intentionally out of scope. Do not send STL files directly to the printer.

## SVG to STL

Choose **SVG to STL** in the app to upload one SVG, preview it, and export one STL. The artwork is centered, scaled from its SVG dimensions, then extruded; the default thickness is 3 mm. Adjust the scale or thickness before generating. Uploads are limited to 5 MB, and the result is checked for valid STL geometry.

OpenSCAD supports common filled SVG vector geometry; unsupported SVG features, open strokes, or empty designs may fail to render. The STL is a single-color mesh and does not preserve SVG colors. Import it into Bambu Studio and review the sliced preview before printing.

## Product templates and custom orders

The **Custom orders** workflow lets you select a product template, fill in its configured fields, add one or more items to a batch, validate them, and download the same production ZIP used by CSV orders. CSV and custom orders use the same validation, planning, rendering and manifest pipeline.

`config/products.json` is the primary product registry. It defines each product's label, description, renderer, OpenSCAD model, fields, defaults, constraints and quality checks. The root `products.json` remains as a compatibility fallback for existing installations. The CSV template download includes the shared `order_id`, `product` and `quantity` columns plus the configured fields for all products. Each row needs the fields required by its selected product; other product columns can be left blank.

The current catalogue demonstrates both renderer types: `nameplate` uses the specialized text-fitting renderer, while `keyring` and `garden_marker` use the generic OpenSCAD renderer. All appear automatically in Custom Orders and use the same validation, planning, rendering and ZIP workflow.

For a new product that can be rendered directly by OpenSCAD, add a model file and a catalogue entry like:

```json
{
  "keychain": {
    "label": "Keychain",
    "renderer": "openscad",
    "model": "models/keychain.scad",
    "defaults": {},
    "fields": {
      "shape": {
        "label": "Shape",
        "type": "select",
        "options": ["round", "tag"],
        "default": "round"
      },
      "width_mm": {
        "label": "Width (mm)",
        "type": "number",
        "min": 15,
        "max": 80,
        "default": 35,
        "parameter": "width"
      },
      "color": {
        "label": "Color",
        "type": "select",
        "options": ["black", "white", "red"],
        "default": "black",
        "render": false
      }
    },
    "constraints": {
      "max_quantity": 100
    }
  }
}
```

Supported field types are `text`, `select`, `number`, `integer` and `boolean`. Text fields can set `required`, `min_length`, and `max_length`; numeric fields can set `min`, `max`, and `step`; select fields set `options`; and fields can set a `default`. Fields without a default are required unless configured otherwise; a default makes a field optional unless `required: true` is set. A field's `parameter` maps it to a differently named OpenSCAD variable. Fields with `render: false` are retained in the order and manifest but are not passed to OpenSCAD. This is suitable for slicer/color metadata: STL files do not preserve color.

The generic `openscad` renderer sends defaults and configured field values to the model as OpenSCAD `-D` parameters and validates the resulting STL. The nameplate continues to use its specialized text-measurement and physical-fit renderer. New products needing different geometry validation or planning rules require a corresponding renderer implementation in `engine.py`; adding a model file alone cannot supply those product-specific rules.

## Order CSV

```csv
order_id,product,name,base_type,quantity
1001,nameplate,Sophie,oval,1
1002,nameplate,James,rectangle,1
1003,nameplate,Olivia,oval,2
```

- `order_id`: letters, digits, underscores or hyphens; starts with a letter/digit. The same order ID can appear on multiple rows.
- `product`: `nameplate`, `keyring` or `garden_marker`.
- `name`: 1–25 characters after trimming and NFC normalisation; Latin letters (ASCII, Latin-1 and Latin Extended-A), single spaces, hyphens and straight/curly apostrophes between letters. Other writing systems, emojis, digits and arbitrary punctuation are not supported in this first version.
- `base_type`: `oval` or `rectangle` (rounded corners).
- `font`: optional OpenSCAD font specifier. Defaults to `Liberation Sans:style=Bold`; supported choices are Liberation Sans Bold, Liberation Serif Bold, DejaVu Sans Bold, DejaVu Serif Bold, and DejaVu Sans Mono Bold.
- `quantity`: whole number, 1–100 per row, 500 total units per batch. Extra columns are ignored. CSV limit: 1 MB.

`examples/orders.csv` contains six valid rows (seven print units). `examples/invalid_orders.csv` contains two strings that meet the character limit but fail physical-fit validation with the tested font.

This is Forma's internal format, not an Etsy export format. A future importer can translate marketplace orders to these columns.

## Design rules

Edit `config/products.json` and restart the app to apply catalogue changes. The root `products.json` is used only when the config catalogue is absent. Defaults are deliberately preliminary:

| Setting | Default |
|---|---|
| Base width | 40–120 mm |
| Base depth | 24 mm |
| Base thickness | 2 mm |
| Raised text | 2 mm |
| Preferred/minimum OpenSCAD font size | 12 / 9 mm |
| Text bounding-box clearance | 3 mm |
| Rectangle corner radius | 2 mm |
| Font | Liberation Sans Bold |

The engine measures the actual text mesh generated at the preferred size, centers its true bounding box, and computes the minimum base width that accommodates it. It tries the preferred size first, then reduces the lettering in 0.25 mm steps if necessary. For ovals, the corners of the padded text rectangle must fit within the polygonal ellipse, which is conservative and can require wider bases than a human designer would choose. Names that cannot fit at the minimum font size are rejected; text is never truncated.

The minimum font size is **not** a minimum stroke-width guarantee. Glyph-by-glyph coverage and fine strokes are not verified by the engine. Confirm appearance, adhesion, layer transition, readability and strength on your printer before listing products for sale. The default product is a flat raised-letter plaque, not a freestanding upright sign.

## Repository layout

```text
okja/
  app.py                  Local Streamlit interface
  engine.py               CSV validation, measurement, fitting and STL export
  config/
    products.json         Primary product catalogue and constraints
  products.json           Compatibility catalogue fallback
  models/
    nameplate.scad        Reference parametric nameplate
    svg_extrusion.scad    SVG-to-STL extrusion template
    components/
      bases.scad          Reusable base geometry
      lettering.scad      Reusable text geometry
    products/
      keyring.scad        Generic OpenSCAD keyring
      garden_marker.scad  Generic OpenSCAD garden marker
  examples/
    orders.csv            Valid sample batch
    invalid_orders.csv    Physical-fit rejection examples
  tests/
    test_engine.py        Unit and OpenSCAD integration tests
    test_app.py           Custom-order UI test
  requirements.txt        UI dependency
  run.command             macOS launcher (also works via bash on Linux)
  run.bat                 Windows launcher
  .gitignore
  README.md
```

`engine.py` uses only Python's standard library. OpenSCAD is called as a subprocess without a shell. No experimental `textmetrics()` feature is required. Measurement and final generation use the same SCAD text geometry. Identical designs are rendered once per batch, then copied for quantities. The ZIP includes `manifest.csv` with file names, dimensions, quantities as individual unit rows and validation status.

To add a product:

1. Create a parametric `.scad` file in `models/products/` or `models/`.
2. Register it in `config/products.json` with a unique key, label, description, renderer, model path, fields and constraints.
3. Use `parameter` on a field when its catalogue key differs from the OpenSCAD variable name.
4. Choose `openscad` for straightforward generic rendering, or `nameplate` for the existing text-measurement and fitting workflow.
5. Declare quality checks such as `valid_nonempty_geometry` and `printer_build_dimensions`; product-specific rules can be implemented in `engine.py` when geometry depends on relationships between fields.
6. Add a sample CSV or unit/integration test so the complete validate-and-export workflow is covered.

Existing models can share components under `models/components/`. The nameplate uses reusable base and lettering modules. Keep the `mode="measure"`/`mode="model"` convention for personalized lettering models.

## Developer commands (optional)

From the repository folder:

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Generate a batch without Streamlit:

```bash
python engine.py examples/orders.csv sample_batch.zip
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

Unit tests require no extra libraries. Rendering integration tests are skipped if OpenSCAD is not installed. The repository was tested with OpenSCAD 2021.01 on Linux. The suite covers nameplate fitting, font selection, SVG conversion, generic OpenSCAD products and keyring validation. Geometrical checks are not a guarantee of physical printability; all exported models should still be reviewed in a slicer before printing.

## Interface styling

The Streamlit interface uses `ui_theme.py` for centralized colour, typography and spacing tokens. The warm ivory/cream, sage, terracotta and charcoal palette is applied through a small supported-CSS layer, while product controls and workflow logic remain native Streamlit components. Custom product fields are still rendered dynamically by `render_parameter_widgets`; adding a model does not require a separate frontend layout.

## Data and repository hygiene

Keep this repository private if desired. Do not commit actual customer CSVs or manifests: use a separate local `orders/` folder (ignored by Git) or store them outside the repository. Generated STL/ZIP files, Python caches, and the virtual environment are ignored. A production ZIP contains personal names and order identifiers; handle it accordingly. This app has no database or external order API. It does not send orders to a cloud service.
