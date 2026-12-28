# test/test_dispatch_search.py

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from ui.widgets.inventory.tabs_dispatch import BarcodeLineEdit, DispatchTab


_APP = QApplication.instance() or QApplication([])


class _FakeLocations:
    def get_location_hierarchy(self):
        return []

    def get_all_locations_flat(self):
        return []


class _FakeExitLocations:
    def get_all_exit_locations(self, include_inactive=False):
        return []


class _FakeBatches:
    def __init__(self, items):
        self.items = items

    def get_all_batches_with_details(self):
        return list(self.items)


class _FakeManager:
    def __init__(self, items):
        self.locations = _FakeLocations()
        self.exit_locations = _FakeExitLocations()
        self.batches = _FakeBatches(items)


class DispatchSearchTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            {
                "Batch_ID": 1,
                "Product_ID": 10,
                "Product_Name": "Hémoglobine Control",
                "Lot_Number": "LOT-A1",
                "Internal_Barcode": "2618001",
                "Barcode": "BAR-HEMO",
                "Quantity_Current": 5,
                "Location_ID": 1,
                "Location_Name": "Frigo 1",
            },
            {
                "Batch_ID": 2,
                "Product_ID": 20,
                "Product_Name": "Anti-CCP Reagent",
                "Lot_Number": "LOT-B2",
                "Internal_Barcode": "2618002",
                "Barcode": "BAR-CCP",
                "Quantity_Current": 3,
                "Location_ID": 1,
                "Location_Name": "Frigo 1",
            },
        ]
        self.tab = DispatchTab(_FakeManager(self.items))

    def test_barcode_line_edit_preserves_french_chars_when_typing_name(self):
        edit = BarcodeLineEdit()
        edit.setText("H")
        ev_eacute = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Eacute, Qt.NoModifier, "é")
        edit.keyPressEvent(ev_eacute)
        self.assertEqual(edit.text(), "Hé")

        edit.setText("Anti")
        ev_minus = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Minus, Qt.NoModifier, "-")
        edit.keyPressEvent(ev_minus)
        self.assertEqual(edit.text(), "Anti-")

    def test_barcode_line_edit_converts_azerty_digits_for_scanner(self):
        edit = BarcodeLineEdit()
        ev_eacute = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Eacute, Qt.NoModifier, "é")
        edit.keyPressEvent(ev_eacute)
        self.assertEqual(edit.text(), "2")

    def test_typing_name_does_not_trigger_scan_timer(self):
        self.tab.barcode_input.setText("Hémoglobine")
        self.assertFalse(self.tab.scan_timer.isActive())

    def test_short_numeric_search_does_not_trigger_scan_timer(self):
        self.tab.barcode_input.setText("100")
        self.assertFalse(self.tab.scan_timer.isActive())

    def test_typing_barcode_triggers_scan_timer(self):
        self.tab.barcode_input.setText("2618001")
        self.assertTrue(self.tab.scan_timer.isActive())
        self.tab.scan_timer.stop()

    def test_enter_with_unique_product_name_adds_batch(self):
        self.tab.barcode_input.setText("anti-ccp")
        self.tab.process_scan_buffer()
        self.assertEqual(self.tab.table.rowCount(), 1)
        self.assertIn("Anti-CCP Reagent", self.tab.table.item(0, 0).text())


if __name__ == "__main__":
    unittest.main()
