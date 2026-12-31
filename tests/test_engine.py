import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import (CATALOGUE, ROOT, OrderError, RenderError, clean_name, find_openscad,
                    csv_template, fit_dimensions, generate_batch, make_order,
                    parse_csv, plan_orders,
                    render_svg_stl, svg_preview_markup, validate_svg)

HEADER = "order_id,product,name,base_type,quantity\n"
C = CATALOGUE["nameplate"]["constraints"]
SVG = (b'<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="10mm" '
       b'viewBox="0 0 10 10"><rect x="1" y="2" width="6" height="5"/></svg>')


class ValidationTests(unittest.TestCase):
    def test_sample(self):
        orders, errors = parse_csv((ROOT / "examples/orders.csv").read_bytes())
        self.assertEqual(errors, [])
        self.assertEqual(sum(o.quantity for o in orders), 7)

    def test_invalid_rows(self):
        rows = ["1,nameplate,,oval,1", "2,nameplate,James,snowflake,1",
                "3,nameplate,James,oval,0", "4,unknown,James,oval,1",
                "5,nameplate," + "W"*26 + ",oval,1", "6,nameplate,=bad,oval,1",
                "../7,nameplate,James,oval,1", "8,nameplate,James,oval,1.5"]
        orders, errors = parse_csv((HEADER + "\n".join(rows)).encode())
        self.assertEqual(orders, [])
        self.assertEqual(len(errors), len(rows))

    def test_unicode(self):
        self.assertEqual(clean_name(" Mari\u0301a-José ", 25), "María-José")
        self.assertEqual(clean_name("O’Connor", 25), "O’Connor")
        with self.assertRaises(OrderError):
            clean_name('A"; cube(100);', 25)

    def test_csv_headers_and_batch_limit(self):
        self.assertTrue(parse_csv(b"name,quantity\nJames,1\n")[1])
        self.assertTrue(parse_csv((HEADER + "1,nameplate,James,oval,100\n"*6).encode())[1])

    def test_product_fields_drive_csv_and_custom_order_validation(self):
        spec = {
            "renderer": "openscad",
            "fields": {
                "label": {"type": "text", "max_length": 12},
                "size": {"type": "number", "min": 1, "max": 10, "default": 2.5},
                "finish": {
                    "type": "select", "options": ["matte", "gloss"], "default": "matte",
                    "render": False,
                },
            },
            "constraints": {"max_quantity": 4},
        }
        with patch.dict(CATALOGUE, {"test_product": spec}):
            orders, errors = parse_csv(
                b"order_id,product,quantity,label,size,finish\n"
                b"X-1,test_product,2,Sample,4.5,gloss\n")
            self.assertEqual(errors, [])
            self.assertEqual(orders[0].parameters, {
                "label": "Sample", "size": 4.5, "finish": "gloss"})

            custom = make_order(1, "X-2", "test_product", {"label": "Manual"}, 1)
            self.assertEqual(custom.parameters, {
                "label": "Manual", "size": 2.5, "finish": "matte"})

            defaults, errors = parse_csv(
                b"order_id,product,quantity,label,size,finish\n"
                b"X-4,test_product,1,Sample,,\n")
            self.assertEqual(errors, [])
            self.assertEqual(defaults[0].parameters["size"], 2.5)
            self.assertEqual(defaults[0].parameters["finish"], "matte")

            _, errors = parse_csv(
                b"order_id,product,quantity,label,size,finish\n"
                b"X-3,test_product,1,Sample,11,matte\n")
            self.assertIn("size must be at most 10", errors[0])

            _, errors = parse_csv(
                b"order_id,product,quantity,name,base_type\n"
                b"X-5,nameplate,1,Sam,\n")
            self.assertIn("Base shape is required", errors[0])

            headers = next(csv.reader(io.StringIO(csv_template().decode("utf-8-sig"))))
            self.assertEqual(headers[:3], ["order_id", "product", "quantity"])
            self.assertIn("label", headers)

    def test_nameplate_font_defaults_and_selection(self):
        order = make_order(1, "FONT-1", "nameplate", {"name": "Sam", "base_type": "oval"}, 1)
        self.assertEqual(order.parameters["font"], "Liberation Sans:style=Bold")

        order = make_order(1, "FONT-2", "nameplate", {
            "name": "Sam", "base_type": "oval", "font": "DejaVu Serif:style=Bold"
        }, 1)
        self.assertEqual(order.parameters["font"], "DejaVu Serif:style=Bold")

        _, errors = parse_csv(
            b"order_id,product,name,base_type,quantity,font\n"
            b"1,nameplate,Sam,oval,1,Missing Font\n")
        self.assertIn("Choose a valid font", errors[0])

    def test_garden_marker_catalogue_defaults(self):
        order = make_order(1, "GARDEN-1", "garden_marker", {}, 1)
        self.assertEqual(order.parameters["plant"], "Thyme")
        self.assertEqual(CATALOGUE["garden_marker"]["renderer"], "openscad")
        self.assertTrue((ROOT / CATALOGUE["garden_marker"]["model"]).is_file())

    def test_fit(self):
        rect = fit_dimensions("rectangle", 70, 10, C)
        oval = fit_dimensions("oval", 70, 10, C)
        self.assertGreater(oval[0], rect[0])
        self.assertEqual(rect[1], 1)
        self.assertLess(fit_dimensions("rectangle", 130, 10, C)[1], 1)
        with self.assertRaises(OrderError):
            fit_dimensions("oval", 300, 10, C)

    def test_validate_svg(self):
        validate_svg(SVG)
        with self.assertRaisesRegex(OrderError, "not an SVG"):
            validate_svg(b"<html/>")
        with self.assertRaisesRegex(OrderError, "Invalid SVG"):
            validate_svg(b"<svg>")

    def test_svg_preview_strips_active_content(self):
        uploaded = (b'<svg xmlns="http://www.w3.org/2000/svg">'
                    b'<script>alert(1)</script><rect width="5" height="5" '
                    b'onload="alert(1)" fill="red"/></svg>')
        preview = svg_preview_markup(uploaded)
        self.assertIn("<svg", preview)
        self.assertIn("<rect", preview)
        self.assertNotIn("<script", preview)
        self.assertNotIn("onload", preview)


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.exe = find_openscad()
        except RenderError as exc:
            raise unittest.SkipTest(str(exc))

    def test_render_sample_and_manifest(self):
        orders, errors = parse_csv((ROOT / "examples/orders.csv").read_bytes())
        self.assertEqual(errors, [])
        plans, errors = plan_orders(orders, self.exe)
        self.assertEqual(errors, [])
        self.assertEqual(len(plans), len(orders))
        data = generate_batch(plans, self.exe)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files = [n for n in z.namelist() if n.endswith(".stl")]
            self.assertEqual(len(files), 7)
            self.assertEqual(len(set(files)), 7)
            self.assertNotEqual(z.read(files[0]), z.read(files[1]))
            self.assertIsNone(z.testzip())
            manifest = list(csv.DictReader(io.StringIO(z.read("manifest.csv").decode("utf-8-sig"))))
            self.assertEqual(len(manifest), 7)
            self.assertEqual(set(files), {r["file"] for r in manifest})

    def test_reject_long_but_within_character_limit(self):
        orders, errors = parse_csv((HEADER + "1,nameplate," + "W"*25 + ",oval,1\n").encode())
        self.assertEqual(errors, [])
        plans, errors = plan_orders(orders, self.exe)
        self.assertFalse(plans)
        self.assertIn("cannot fit", errors[0])

    def test_nameplate_renders_selected_font(self):
        data = (
            b"order_id,product,name,base_type,quantity,font\n"
            b"FONT-1,nameplate,Sam,oval,1,DejaVu Serif:style=Bold\n"
        )
        orders, errors = parse_csv(data)
        self.assertEqual(errors, [])
        plans, errors = plan_orders(orders, self.exe)
        self.assertEqual(errors, [])
        batch = generate_batch(plans, self.exe)
        with zipfile.ZipFile(io.BytesIO(batch)) as archive:
            manifest = list(csv.DictReader(
                io.StringIO(archive.read("manifest.csv").decode("utf-8-sig"))))
            parameters = json.loads(manifest[0]["parameters_json"])
            self.assertEqual(parameters["font"], "DejaVu Serif:style=Bold")

    def test_keyring_product_batch(self):
        data = (
            b"order_id,product,quantity,width,depth,thickness,hole_diameter,shape\n"
            b"KEY-1,keyring,2,50,18,3,6,rounded\n"
        )
        orders, errors = parse_csv(data)
        self.assertEqual(errors, [])
        plans, errors = plan_orders(orders, self.exe)
        self.assertEqual(errors, [])
        batch = generate_batch(plans, self.exe)
        with zipfile.ZipFile(io.BytesIO(batch)) as archive:
            stl_files = [name for name in archive.namelist() if name.endswith(".stl")]
            self.assertEqual(len(stl_files), 2)
            manifest = list(csv.DictReader(
                io.StringIO(archive.read("manifest.csv").decode("utf-8-sig"))))
            self.assertEqual(manifest[0]["parameters_json"],
                             '{"depth": 18.0, "hole_diameter": 6.0, "shape": "rounded", "thickness": 3.0, "width": 50.0}')

    def test_garden_marker_product_batch(self):
        data = (
            b"order_id,product,quantity,plant,width,height,stake_length,thickness,"
            b"relief,font_size,font\n"
            b"GARDEN-1,garden_marker,1,Basil,90,34,95,3.2,0.8,13,"
            b"Liberation Serif:style=Bold\n"
        )
        orders, errors = parse_csv(data)
        self.assertEqual(errors, [])
        plans, errors = plan_orders(orders, self.exe)
        self.assertEqual(errors, [])
        batch = generate_batch(plans, self.exe)
        with zipfile.ZipFile(io.BytesIO(batch)) as archive:
            stl_files = [name for name in archive.namelist() if name.endswith(".stl")]
            self.assertEqual(len(stl_files), 1)
            manifest = list(csv.DictReader(
                io.StringIO(archive.read("manifest.csv").decode("utf-8-sig"))))
            self.assertEqual(manifest[0]["product"], "garden_marker")
            self.assertEqual(json.loads(manifest[0]["parameters_json"])["plant"], "Basil")

    def test_keyring_hole_must_fit_inside_depth(self):
        with self.assertRaisesRegex(OrderError, "Hole diameter"):
            make_order(1, "KEY-2", "keyring", {
                "width": 45, "depth": 12, "thickness": 3,
                "hole_diameter": 12, "shape": "rounded"
            }, 1)

    def test_render_svg_to_stl(self):
        data, (lo, hi) = render_svg_stl(SVG, 3.0, 100.0, self.exe)
        self.assertGreater(len(data), 84)
        self.assertAlmostEqual(hi[2] - lo[2], 3.0, delta=0.01)
        self.assertAlmostEqual(hi[0] - lo[0], 6.0, delta=0.01)
        self.assertAlmostEqual(hi[1] - lo[1], 5.0, delta=0.01)

    def test_generic_openscad_template_batch(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "box.scad"
            model.write_text("cube([width, 2, 1]);", encoding="utf-8")
            spec = {
                "label": "Test box",
                "renderer": "openscad",
                "model": str(model),
                "fields": {
                    "width": {"type": "number", "min": 1, "max": 20, "default": 5},
                    "color": {
                        "type": "select", "options": ["blue", "red"], "default": "blue",
                        "render": False,
                    },
                },
            }
            with patch.dict(CATALOGUE, {"test_box": spec}):
                orders, errors = parse_csv(
                    b"order_id,product,quantity,width,color\n"
                    b"BOX-1,test_box,1,7,red\n")
                self.assertEqual(errors, [])
                plans, errors = plan_orders(orders, self.exe)
                self.assertEqual(errors, [])
                self.assertAlmostEqual(plans[0].bounds[1][0] - plans[0].bounds[0][0], 7)
                batch = generate_batch(plans, self.exe)
                with zipfile.ZipFile(io.BytesIO(batch)) as archive:
                    stl_files = [name for name in archive.namelist() if name.endswith(".stl")]
                    self.assertEqual(len(stl_files), 1)
                    manifest = list(csv.DictReader(
                        io.StringIO(archive.read("manifest.csv").decode("utf-8-sig"))))
                    self.assertEqual(json.loads(manifest[0]["parameters_json"])["color"], "red")


if __name__ == "__main__":
    unittest.main()
