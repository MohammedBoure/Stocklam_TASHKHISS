# test/test_exit_locations.py

import os
import unittest
from contextlib import contextmanager
from decimal import Decimal
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from database.exit_location_manager import ExitLocationManager
from database.inventory_batch_manager import InventoryBatchManager
from database.stock_movement_log_manager import StockMovementLogManager
from ui.widgets.history import MovementHistoryTab
from ui.widgets.inventory.dialogs import WasteDialog
from ui.widgets.inventory.quick_actions import QuickConsumeDialog
from ui.widgets.inventory.tabs_dispatch import DispatchTab
from ui.widgets.master_data.dialogs import ExitLocationDialog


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
        self.autocommit = True
        self.committed = False
        self.rolled_back = False

    def cursor(self, dictionary=False):
        return self._cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def is_connected(self):
        return True

    def close(self):
        pass


class _FakeDB:
    def __init__(self, cursor):
        self._conn = _FakeConn(cursor)

    @contextmanager
    def get_db_connection(self):
        yield self._conn

    def get_raw_connection(self):
        return self._conn


class ExitLocationBackendTests(unittest.TestCase):
    def test_exit_location_manager_crud(self):
        cursor = _FakeCursor(
            lastrowid=7,
            rowcount=1,
            fetchall_results=[[
                {"Exit_Location_ID": 7, "Location_Name": "Biochimie", "Description": "Paillasse", "Is_Active": True}
            ]],
        )
        mgr = ExitLocationManager(_FakeDB(cursor))

        new_id = mgr.add_exit_location("  Biochimie  ", "Paillasse")
        self.assertEqual(new_id, 7)
        self.assertIn("INSERT INTO Exit_Locations", cursor.executed[0][0])
        self.assertEqual(cursor.executed[0][1], ("Biochimie", "Paillasse"))

        self.assertTrue(mgr.update_exit_location(7, "Biochimie A", "Salle 2"))
        self.assertTrue(mgr.set_active_status(7, False))
        rows = mgr.get_all_exit_locations(include_inactive=False)
        self.assertEqual(len(rows), 1)
        self.assertIn("WHERE Is_Active = TRUE", cursor.executed[-1][0])

    def test_movement_log_persists_and_filters_exit_location_id(self):
        cursor = _FakeCursor(fetchone_results=[(12,)], lastrowid=55)
        log_mgr = StockMovementLogManager(_FakeDB(cursor))
        StockMovementLogManager._schema_checked = True

        m_id = log_mgr.create_movement_log(
            product_id=10,
            movement_type="Patient_Test",
            qty_change=Decimal("-2"),
            unit_used="Boîte",
            batch_id=101,
            user_id=3,
            exit_location_id=7,
            notes="Sortie test",
            external_cursor=cursor,
        )
        self.assertEqual(m_id, 55)
        insert_sql, insert_params = cursor.executed[0]
        self.assertIn("Exit_Location_ID", insert_sql)
        self.assertEqual(insert_params[5], 7)

        query_cursor = _FakeCursor(fetchall_results=[[{"Movement_ID": 55, "Exit_Location_Name": "Biochimie"}]])
        query_mgr = StockMovementLogManager(_FakeDB(query_cursor))
        rows = query_mgr.get_movements_log(exit_location_id=7, search_text="Biochimie")
        self.assertEqual(rows[0]["Exit_Location_Name"], "Biochimie")
        self.assertIn("LEFT JOIN Exit_Locations el", query_cursor.executed[0][0])
        self.assertIn("m.Exit_Location_ID = %s", query_cursor.executed[0][0])
        self.assertIn("el.Location_Name", query_cursor.executed[0][0])

    def test_batch_consume_and_waste_pass_exit_location_id(self):
        cursor = _FakeCursor(fetchone_results=[(10, 5, "Available", "Boîte"), (3,)], lastrowid=88)
        batch_mgr = InventoryBatchManager(_FakeDB(cursor))
        StockMovementLogManager._schema_checked = True

        ok = batch_mgr.direct_consume_batch_unit(101, qty=2, user_id=1, exit_location_id=4)
        self.assertTrue(ok)
        insert_call = next(c for c in cursor.executed if "INSERT INTO Stock_Movement_Log" in c[0])
        self.assertEqual(insert_call[1][5], 4)

        w_cursor = _FakeCursor(
            fetchone_results=[{"Product_ID": 10, "Quantity_Current": 5, "Stock_Unit": "Boîte"}, (4,)],
            lastrowid=89,
        )
        w_mgr = InventoryBatchManager(_FakeDB(w_cursor))
        ok_w = w_mgr.adjust_batch_quantity(
            101, -1, "Waste", reason_id=2, user_id=1, exit_location_id=6, notes="Cassé"
        )
        self.assertTrue(ok_w)
        w_insert = next(c for c in w_cursor.executed if "INSERT INTO Stock_Movement_Log" in c[0])
        self.assertEqual(w_insert[1][5], 6)
        self.assertEqual(w_insert[1][8], "Cassé")


class ExitLocationUITests(unittest.TestCase):
    def setUp(self):
        self.exit_locations = [
            {"Exit_Location_ID": 1, "Location_Name": "Paillasse Biochimie", "Is_Active": True},
            {"Exit_Location_ID": 2, "Location_Name": "Hématologie", "Is_Active": True},
        ]
        self.batch = {
            "Batch_ID": 101,
            "Product_ID": 1,
            "Product_Name": "Glucose",
            "Lot_Number": "L1",
            "Quantity_Current": 5,
            "Location_ID": 1,
            "Location_Name": "Frigo A",
            "Internal_Barcode": "2601001",
            "Expiry_Date": "2027-01-01",
        }

    def test_quick_consume_dialog_requires_exit_location(self):
        dlg = QuickConsumeDialog(self.batch, exit_locations=self.exit_locations)
        with patch.object(QMessageBox, "warning") as warn_mock:
            dlg.accept()
            self.assertEqual(warn_mock.call_count, 1)
            self.assertEqual(dlg.result(), 0)

        dlg.exit_loc_combo.setCurrentIndex(1)
        dlg.accept()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(dlg.get_exit_location_id(), 1)

    def test_waste_dialog_requires_exit_location(self):
        reasons = [{"Reason_ID": 1, "Reason_Name": "Périmé"}]
        dlg = WasteDialog(self.batch, reasons, source_type="Batch", exit_locations=self.exit_locations)
        with patch.object(QMessageBox, "warning") as warn_mock:
            dlg.accept()
            self.assertEqual(warn_mock.call_count, 1)
            self.assertEqual(dlg.result(), 0)

        dlg.exit_loc_combo.setCurrentIndex(2)
        dlg.notes.setText("Flacon endommagé")
        dlg.accept()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        data = dlg.get_data()
        self.assertEqual(data["Exit_Location_ID"], 2)
        self.assertEqual(data["Notes"], "Flacon endommagé")

    def test_exit_location_dialog_requires_name(self):
        dlg = ExitLocationDialog()
        with patch.object(QMessageBox, "warning") as warn_mock:
            dlg.accept()
            self.assertEqual(warn_mock.call_count, 1)
            self.assertEqual(dlg.result(), 0)

        dlg.name_input.setText("Urgences")
        dlg.desc_input.setText("Service 24/7")
        dlg.accept()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        self.assertEqual(
            dlg.get_data(),
            {"Location_Name": "Urgences", "Description": "Service 24/7", "Is_Active": True},
        )

    def test_dispatch_tab_blocks_consume_without_exit_location(self):
        class _Locations:
            def get_location_hierarchy(self):
                return []

            def get_all_locations_flat(self):
                return []

        class _ExitLocs:
            def __init__(self, items):
                self.items = items

            def get_all_exit_locations(self, include_inactive=False):
                return list(self.items)

        class _Batches:
            def __init__(self, batch):
                self.batch = batch
                self.consumed = []

            def get_all_batches_with_details(self):
                return [self.batch]

            def direct_consume_batch_unit(self, batch_id, qty, user_id=None, exit_location_id=None):
                self.consumed.append((batch_id, qty, user_id, exit_location_id))
                return True

        class _Mgr:
            def __init__(self, batch, locs):
                self.locations = _Locations()
                self.exit_locations = _ExitLocs(locs)
                self.batches = _Batches(batch)

        mgr = _Mgr(self.batch, self.exit_locations)
        tab = DispatchTab(mgr)
        tab.add_to_table([self.batch])

        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
             patch.object(QMessageBox, "warning") as warn_mock:
            tab.execute_bulk_action("consume")
            self.assertEqual(warn_mock.call_count, 1)
            self.assertEqual(mgr.batches.consumed, [])

        tab.combo_default_exit_loc.setCurrentIndex(2)
        tab.apply_default_exit_location_to_all()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
             patch.object(QMessageBox, "information"):
            tab.execute_bulk_action("consume")
        self.assertEqual(mgr.batches.consumed, [(101, 1, None, 2)])

    def test_history_tab_displays_exit_location_column(self):
        class _ExitLocs:
            def get_all_exit_locations(self, include_inactive=False):
                return [{"Exit_Location_ID": 1, "Location_Name": "Paillasse Biochimie", "Is_Active": True}]

        class _Movement:
            def get_movements_count(self, **kwargs):
                return 1

            def get_movements_log(self, limit=50, offset=0, **kwargs):
                return [{
                    "Movement_ID": 1,
                    "Transaction_Date": "2026-12-27 10:00:00",
                    "Product_Name": "Glucose",
                    "Batch_Barcode": "2601001",
                    "Lot_Number": "L1",
                    "Movement_Type": "Patient_Test",
                    "Qty_Change": -1,
                    "Batch_Historical_Stock": 4,
                    "Location_Name": "Frigo A",
                    "Exit_Location_Name": "Paillasse Biochimie",
                    "Operator_Name": "Admin",
                    "Reason_Name": "",
                    "Notes": "",
                }]

        class _Mgr:
            exit_locations = _ExitLocs()
            movement = _Movement()

        tab = MovementHistoryTab(_Mgr())
        self.assertEqual(tab.table.horizontalHeaderItem(8).text(), "Lieu de Sortie")
        self.assertEqual(tab.table.item(0, 8).text(), "Paillasse Biochimie")
        self.assertEqual(tab.combo_exit_loc.count(), 2)


if __name__ == "__main__":
    unittest.main()
