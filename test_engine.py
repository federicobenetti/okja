import csv
import io
import unittest
import zipfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import (CATALOGUE, ROOT, OrderError, RenderError, clean_name, find_openscad,
                    fit_dimensions, generate_batch, parse_csv, plan_orders)

HEADER = "order_id,product,name,base_type,quantity\n"
C = CATALOGUE["nameplate"]["constraints"]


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

    def test_fit(self):
        rect = fit_dimensions("rectangle", 70, 10, C)
        oval = fit_dimensions("oval", 70, 10, C)
        self.assertGreater(oval[0], rect[0])
        self.assertEqual(rect[1], 1)
        self.assertLess(fit_dimensions("rectangle", 130, 10, C)[1], 1)
        with self.assertRaises(OrderError):
            fit_dimensions("oval", 300, 10, C)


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


if __name__ == "__main__":
    unittest.main()
