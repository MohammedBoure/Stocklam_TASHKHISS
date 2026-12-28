# test/test_dci.py

import os
import unittest
from contextlib import contextmanager
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from database.dci_manager import DCIManager
from database.product_manager import ProductManager
from ui.widgets.inventory.tabs_batches import BatchesTab
from ui.widgets.master_data.dialogs import DCIDialog, ProductDialog


_APP = QApplication.instance() or QApplication([])


class _FakeCursor:
    def __init__(self, fetchone_results=None, fetchall_results=None, lastrowid=1, rowcount=1):
        self.executed = []
        self._fetchone_results = list(fetchone_results or [])
        self._fetchall_results = list(fetchall_results or [])
        self.lastrowid = lastrowid
        self.rowcount = rowcount

    def execute(self, query, params=None):
        self.executed.append((query, params))

    def fetchone(self):
        return self._fetchone_results.pop(0) if self._fetchone_results else None

    def fetchall(self):
        return self._fetchall_results.pop(0) if self._fetchall_results else []

    def close(self):
        pass


class _FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self, dictionary=False):
        return self._cursor

    def commit(self):
        pass

    def rollback(self):
        pass


class _FakeDB:
    def __init__(self, cursor):
        self._conn = _FakeConn(cursor)

    @contextmanager
    def get_db_connection(self):
        yield self._conn


class DCIBackendTests(unittest.TestCase):
    def test_dci_manager_crud_and_delete_guard(self):
        cursor = _FakeCursor(
            lastrowid=3,
            rowcount=1,
            fetchone_results=[(2,), (0,)],
            fetchall_results=[[
                {"DCI_ID": 3, "DCI_Name": "Paracétamol", "Description": "Antalgique"}
            ]],
        )
        mgr = DCIManager(_FakeDB(cursor))

        self.assertEqual(mgr.add_dci("  Paracétamol  ", "Antalgique"), 3)
        self.assertEqual(cursor.executed[0][1], ("Paracétamol", "Antalgique"))
        self.assertTrue(mgr.update_dci(3, "Paracétamol 1g", "Comprimé"))
        self.assertEqual(len(mgr.get_all_dcis()), 1)

        ok_blocked, _ = mgr.soft_delete_dci(3)
        self.assertFalse(ok_blocked)

        ok_deleted, _ = mgr.soft_delete_dci(3)
        self.assertTrue(ok_deleted)

    def test_product_manager_supports_optional_dci(self):
        cursor = _FakeCursor(fetchall_results=[[{"Product_ID": 1, "DCI_Name": "Paracétamol"}]])
        mgr = ProductManager(_FakeDB(cursor))

        ok = mgr.add_product({
            "Product_Name": "Doliprane",
            "Family_ID": 1,
            "Manuf_ID": 1,
            "DCI_ID": 5,
        })
        self.assertTrue(ok)
        insert_sql, insert_params = cursor.executed[0]
        self.assertIn("DCI_ID", insert_sql)
        self.assertIn(5, insert_params)

        rows = mgr.search_products("para")
        self.assertEqual(rows[0]["DCI_Name"], "Paracétamol")
        self.assertIn("LEFT JOIN DCI d", cursor.executed[1][0])
        self.assertIn("d.DCI_Name LIKE %s", cursor.executed[1][0])


class DCIUITests(unittest.TestCase):
    def test_dci_dialog_requires_name(self):
        dlg = DCIDialog()
        with patch.object(QMessageBox, "warning") as warn_mock:
            dlg.accept()
            self.assertEqual(warn_mock.call_count, 1)
            self.assertEqual(dlg.result(), 0)

        dlg.name_input.setText("Amoxicilline")
        dlg.desc_input.setText("Antibiotique")
        dlg.accept()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(dlg.get_data(), {"DCI_Name": "Amoxicilline", "Description": "Antibiotique"})

    def test_product_dialog_optional_dci_selection(self):
        dcis = [
            {"DCI_ID": 1, "DCI_Name": "Paracétamol"},
            {"DCI_ID": 2, "DCI_Name": "Ibuprofène"},
        ]
        dlg = ProductDialog(
            manufacturers=[{"Manuf_ID": 1, "Manuf_Name": "LabA"}],
            automates=[],
            families=[{"Family_ID": 1, "Family_Name": "Antalgiques"}],
            packaging_units=[{"Unit_Name": "Boîte"}],
            dcis=dcis,
        )
        dlg.name_input.setText("Produit Test")
        self.assertIsNone(dlg.get_data()["DCI_ID"])

        idx = dlg.dci_combo.findData(2)
        dlg.dci_combo.setCurrentIndex(idx)
        self.assertEqual(dlg.get_data()["DCI_ID"], 2)

        dlg.dci_combo.setEditText("")
        self.assertIsNone(dlg.get_data()["DCI_ID"])

    def test_product_dialog_resolves_typed_dci_and_rejects_invalid_dci(self):
        dcis = [
            {"DCI_ID": 1, "DCI_Name": "Paracétamol"},
            {"DCI_ID": 2, "DCI_Name": "Ibuprofène"},
        ]
        dlg = ProductDialog(
            manufacturers=[{"Manuf_ID": 1, "Manuf_Name": "LabA"}],
            automates=[],
            families=[{"Family_ID": 1, "Family_Name": "Antalgiques"}],
            packaging_units=[{"Unit_Name": "Boîte"}],
            dcis=dcis,
        )
        dlg.name_input.setText("Produit Test")

        # Simulate user typing exact DCI name without clicking the popup item
        dlg.dci_combo.setEditText("ibuprofène")
        dlg._filter_combo(dlg.dci_combo, dcis, "DCI_Name", "DCI_ID", "ibuprofène")
        self.assertIsNone(dlg.dci_combo.currentData())
        dlg.accept()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(dlg.get_data()["DCI_ID"], 2)

        # Simulate user typing an unmatched DCI name -> must NOT silently clear to None
        dlg2 = ProductDialog(
            manufacturers=[{"Manuf_ID": 1, "Manuf_Name": "LabA"}],
            automates=[],
            families=[{"Family_ID": 1, "Family_Name": "Antalgiques"}],
            packaging_units=[{"Unit_Name": "Boîte"}],
            dcis=dcis,
            data={"Product_Name": "Produit Test", "DCI_ID": 1},
        )
        dlg2.dci_combo.setEditText("DCI Inexistante")
        with patch.object(QMessageBox, "warning") as warn_mock:
            dlg2.accept()
            self.assertEqual(warn_mock.call_count, 1)
            self.assertEqual(dlg2.result(), 0)
            self.assertIsNone(dlg2.get_data())

    def test_batches_tab_dci_filter_and_search_without_sans_dci_option(self):
        class _Locations:
            def get_location_hierarchy(self):
                return []

            def get_all_locations_flat(self):
                return []

        class _SimpleList:
            def __init__(self, method_name, data):
                setattr(self, method_name, lambda *args, **kwargs: list(data))

        class _Batches:
            def get_all_batches_with_details(self, include_zero_stock=False):
                return [
                    {
                        "Batch_ID": 1,
                        "Product_ID": 10,
                        "Product_Name": "Doliprane",
                        "DCI_ID": 1,
                        "DCI_Name": "Paracétamol",
                        "Lot_Number": "L1",
                        "Quantity_Current": 5,
                        "Quantity_Initial": 5,
                        "Expiry_Date": "2027-06-01",
                        "Location_ID": 1,
                        "Location_Name": "Rayon A",
                    },
                    {
                        "Batch_ID": 2,
                        "Product_ID": 20,
                        "Product_Name": "Advil",
                        "DCI_ID": 2,
                        "DCI_Name": "Ibuprofène",
                        "Lot_Number": "L2",
                        "Quantity_Current": 4,
                        "Quantity_Initial": 4,
                        "Expiry_Date": "2027-08-01",
                        "Location_ID": 1,
                        "Location_Name": "Rayon A",
                    },
                ]

        class _Mgr:
            locations = _Locations()
            families = _SimpleList("get_all_families", [])
            manufacturers = _SimpleList("get_all_manufacturers", [])
            automates = _SimpleList("get_all_automates", [])
            dci = _SimpleList("get_all_dcis", [
                {"DCI_ID": 1, "DCI_Name": "Paracétamol"},
                {"DCI_ID": 2, "DCI_Name": "Ibuprofène"},
            ])
            batches = _Batches()

        tab = BatchesTab(_Mgr())
        tab.load_data()

        # Verify no "Sans DCI" option exists
        items = [tab.combo_dci.itemText(i) for i in range(tab.combo_dci.count())]
        self.assertEqual(items, ["", "Paracétamol", "Ibuprofène"])
        self.assertEqual(tab.table.horizontalHeaderItem(17).text(), "DCI")
        self.assertEqual(len(tab.filtered_data), 2)

        # Partial DCI text filter
        tab.combo_dci.setEditText("ibu")
        self.assertEqual(len(tab.filtered_data), 1)
        self.assertEqual(tab.filtered_data[0]["Product_Name"], "Advil")
        self.assertEqual(tab.table.item(0, 17).text(), "Ibuprofène")

        # Exact DCI selection
        tab.combo_dci.setCurrentIndex(1)
        self.assertEqual(len(tab.filtered_data), 1)
        self.assertEqual(tab.filtered_data[0]["Product_Name"], "Doliprane")

        # Reset clears DCI filter
        tab.reset_filters()
        self.assertEqual(len(tab.filtered_data), 2)

        # Main search box matches DCI_Name
        tab.search_input.setText("paracét")
        self.assertEqual(len(tab.filtered_data), 1)
        self.assertEqual(tab.filtered_data[0]["Product_Name"], "Doliprane")


if __name__ == "__main__":
    unittest.main()
