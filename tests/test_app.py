import sys
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class CustomOrderUiTests(unittest.TestCase):
    def test_custom_order_uses_selected_template_fields(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        app.radio[0].set_value("Custom orders").run()
        next(widget for widget in app.text_input if widget.label == "Name").set_value("Sam")
        next(button for button in app.button if button.label == "Add order").click().run()

        self.assertFalse(app.exception)
        orders = app.session_state["custom_state"]["orders"]
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0].product, "nameplate")
        self.assertEqual(orders[0].parameters, {
            "name": "Sam",
            "base_type": "oval",
            "font": "Liberation Sans:style=Bold",
        })


if __name__ == "__main__":
    unittest.main()
