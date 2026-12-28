# test/test_backup_manager.py

import os
import tempfile
import unittest
import zipfile
from contextlib import contextmanager
from unittest.mock import patch

import pandas as pd

from database.base.backup_manager import BackupManagerMixin


class _FakeInspector:
    def __init__(self, table_names):
        self._table_names = list(table_names)

    def get_table_names(self):
        return list(self._table_names)


class _FakeEngineConn:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def close(self):
        pass


class _FakeEngine:
    def connect(self):
        return _FakeEngineConn()


class _FakeCursor:
    def __init__(self, tables, columns_by_table, fail_insert_table=None):
        self.tables = list(tables)
        self.columns_by_table = columns_by_table
        self.fail_insert_table = fail_insert_table
        self.executed = []
        self.deleted_tables = []
        self.inserted_by_table = {}
        self.fk_checks_history = []
        self._last_results = []

    def execute(self, query, params=None):
        self.executed.append((query, params))
        upper = query.strip().upper()
        if "SET FOREIGN_KEY_CHECKS = 0" in upper:
            self.fk_checks_history.append(0)
            self._last_results = []
        elif "SET FOREIGN_KEY_CHECKS = 1" in upper:
            self.fk_checks_history.append(1)
            self._last_results = []
        elif upper.startswith("SHOW INDEX"):
            self._last_results = []
        elif upper == "SHOW TABLES":
            self._last_results = [(t,) for t in self.tables]
        elif upper.startswith("SHOW COLUMNS FROM "):
            tbl = query.split("`")[1]
            self._last_results = list(self.columns_by_table[tbl])
        elif upper.startswith("DELETE FROM "):
            tbl = query.split("`")[1]
            self.deleted_tables.append(tbl)
            self._last_results = []
        else:
            self._last_results = []

    def executemany(self, query, rows):
        tbl = query.split("`")[1]
        if self.fail_insert_table and tbl == self.fail_insert_table:
            raise RuntimeError(f"Insert boom on {tbl}")
        self.inserted_by_table[tbl] = list(rows)

    def fetchone(self):
        return self._last_results[0] if self._last_results else None

    def fetchall(self):
        return list(self._last_results)

    def close(self):
        pass


class _FakeRawConn:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False
        self.rolled_back = False
        self._connected = True

    def cursor(self):
        return self._cursor

    def start_transaction(self):
        pass

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def is_connected(self):
        return self._connected

    def close(self):
        self._connected = False


class _DummyBackupDB(BackupManagerMixin):
    def __init__(self, raw_conn=None):
        self.engine = _FakeEngine()
        self._raw_conn = raw_conn

    def get_raw_connection(self):
        return self._raw_conn


class BackupManagerTests(unittest.TestCase):
    def _build_failing_read_sql(self, bad_table):
        def fake_read_sql(query, conn):
            sql_text = str(query)
            if f"`{bad_table}`" in sql_text:
                raise RuntimeError("table unreadable")
            return pd.DataFrame([{"DCI_ID": 1, "DCI_Name": "Paracétamol"}])
        return fake_read_sql

    def test_backup_methods_fail_when_any_table_export_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = _DummyBackupDB()
            inspector = _FakeInspector(["DCI", "Exit_Locations"])
            fake_read = self._build_failing_read_sql("Exit_Locations")

            csv_zip = os.path.join(tmp, "out_csv.zip")
            xlsx_zip = os.path.join(tmp, "out_xlsx.zip")
            multi_dir = os.path.join(tmp, "multi")
            os.makedirs(multi_dir)

            with patch("database.base.backup_manager.sqlalchemy.inspect", return_value=inspector), \
                 patch("database.base.backup_manager.sa_inspect", return_value=inspector), \
                 patch("database.base.backup_manager.pd.read_sql_query", side_effect=fake_read), \
                 patch("database.base.backup_manager.pd.read_sql", side_effect=fake_read):
                ok_csv, msg_csv = db.backup_database_csv(csv_zip)
                ok_xlsx, msg_xlsx = db.backup_database_excel(xlsx_zip)
                ok_multi, msg_multi = db.create_multi_backup([multi_dir], is_auto=True)

            self.assertFalse(ok_csv)
            self.assertIn("Exit_Locations", msg_csv)
            self.assertFalse(os.path.exists(csv_zip))

            self.assertFalse(ok_xlsx)
            self.assertIn("Exit_Locations", msg_xlsx)
            self.assertFalse(os.path.exists(xlsx_zip))

            self.assertFalse(ok_multi)
            self.assertIn("Exit_Locations", msg_multi)
            self.assertEqual(os.listdir(multi_dir), [])

    def test_restore_csv_clears_valid_empty_table_and_orders_correctly(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = os.path.join(tmp, "backup_csv.zip")
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("DCI.csv", "DCI_ID,DCI_Name,Description\n")
                zf.writestr(
                    "Products_Master.csv",
                    "Product_ID,Product_Name,DCI_ID,Created_At,Extra_Old_Col\n1,ProdA,<NULL>,2026-12-28 10:00:00,ignored\n",
                )

            cursor = _FakeCursor(
                tables=["DCI", "Products_Master"],
                columns_by_table={
                    "DCI": [("DCI_ID", "int"), ("DCI_Name", "varchar(200)"), ("Description", "varchar(255)")],
                    "Products_Master": [
                        ("Product_ID", "int"),
                        ("Product_Name", "varchar(255)"),
                        ("DCI_ID", "int"),
                        ("Created_At", "datetime"),
                    ],
                },
            )
            raw_conn = _FakeRawConn(cursor)
            db = _DummyBackupDB(raw_conn)

            ok, _ = db.restore_database_csv(zip_path)
            self.assertTrue(ok)
            self.assertTrue(raw_conn.committed)
            self.assertFalse(raw_conn.rolled_back)
            self.assertEqual(cursor.deleted_tables, ["DCI", "Products_Master"])
            self.assertNotIn("DCI", cursor.inserted_by_table)
            self.assertEqual(
                cursor.inserted_by_table["Products_Master"],
                [(1, "ProdA", None, "2026-12-28 10:00:00")],
            )
            self.assertEqual(cursor.fk_checks_history[-1], 1)

    def test_restore_csv_aborts_when_entire_backup_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = os.path.join(tmp, "empty_csv.zip")
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("DCI.csv", "DCI_ID,DCI_Name\n")

            cursor = _FakeCursor(
                tables=["DCI"],
                columns_by_table={"DCI": [("DCI_ID", "int"), ("DCI_Name", "varchar(200)")]},
            )
            raw_conn = _FakeRawConn(cursor)
            db = _DummyBackupDB(raw_conn)

            ok, _ = db.restore_database_csv(zip_path)
            self.assertFalse(ok)
            self.assertFalse(raw_conn.committed)
            self.assertTrue(raw_conn.rolled_back)
            self.assertEqual(cursor.deleted_tables, [])
            self.assertEqual(cursor.fk_checks_history[-1], 1)

    def test_restore_csv_fails_on_unreadable_empty_byte_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = os.path.join(tmp, "corrupt_csv.zip")
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("DCI.csv", "")

            cursor = _FakeCursor(
                tables=["DCI"],
                columns_by_table={"DCI": [("DCI_ID", "int"), ("DCI_Name", "varchar(200)")]},
            )
            raw_conn = _FakeRawConn(cursor)
            db = _DummyBackupDB(raw_conn)

            ok, msg = db.restore_database_csv(zip_path)
            self.assertFalse(ok)
            self.assertIn("DCI.csv", msg)
            self.assertFalse(raw_conn.committed)
            self.assertTrue(raw_conn.rolled_back)
            self.assertEqual(cursor.deleted_tables, [])
            self.assertEqual(cursor.fk_checks_history[-1], 1)

    def test_restore_excel_normalizes_dates_clears_empty_and_rolls_back_on_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = os.path.join(tmp, "backup_xlsx.zip")
            dci_xlsx = os.path.join(tmp, "DCI.xlsx")
            exit_xlsx = os.path.join(tmp, "Exit_Locations.xlsx")
            sml_xlsx = os.path.join(tmp, "Stock_Movement_Log.xlsx")

            pd.DataFrame(columns=["DCI_ID", "DCI_Name"]).to_excel(dci_xlsx, index=False, engine="openpyxl")
            pd.DataFrame([{"Exit_Location_ID": 1, "Location_Name": "Biochimie"}]).to_excel(
                exit_xlsx, index=False, engine="openpyxl"
            )
            pd.DataFrame([
                {
                    "Movement_ID": 10,
                    "Exit_Location_ID": 1,
                    "Transaction_Date": pd.Timestamp("2026-12-28 09:30:00"),
                    "Legacy_Col": "skip",
                }
            ]).to_excel(sml_xlsx, index=False, engine="openpyxl")

            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.write(dci_xlsx, "DCI.xlsx")
                zf.write(exit_xlsx, "Exit_Locations.xlsx")
                zf.write(sml_xlsx, "Stock_Movement_Log.xlsx")

            columns_by_table = {
                "DCI": [("DCI_ID", "int"), ("DCI_Name", "varchar(200)")],
                "Exit_Locations": [("Exit_Location_ID", "int"), ("Location_Name", "varchar(150)")],
                "Stock_Movement_Log": [
                    ("Movement_ID", "int"),
                    ("Exit_Location_ID", "int"),
                    ("Transaction_Date", "datetime"),
                ],
            }

            # Success case: empty DCI cleared, dates normalized, common_cols enforced, TABLE_IMPORT_ORDER respected
            cursor_ok = _FakeCursor(["DCI", "Exit_Locations", "Stock_Movement_Log"], columns_by_table)
            conn_ok = _FakeRawConn(cursor_ok)
            ok, _ = _DummyBackupDB(conn_ok).restore_database_excel(zip_path)
            self.assertTrue(ok)
            self.assertTrue(conn_ok.committed)
            self.assertEqual(cursor_ok.deleted_tables, ["DCI", "Exit_Locations", "Stock_Movement_Log"])
            self.assertEqual(
                cursor_ok.inserted_by_table["Stock_Movement_Log"],
                [(10, 1, "2026-12-28 09:30:00")],
            )
            self.assertEqual(cursor_ok.fk_checks_history[-1], 1)

            # Failure case: insert error must rollback and return False (no silent success!)
            cursor_fail = _FakeCursor(
                ["DCI", "Exit_Locations", "Stock_Movement_Log"],
                columns_by_table,
                fail_insert_table="Stock_Movement_Log",
            )
            conn_fail = _FakeRawConn(cursor_fail)
            ok_fail, msg_fail = _DummyBackupDB(conn_fail).restore_database_excel(zip_path)
            self.assertFalse(ok_fail)
            self.assertFalse(conn_fail.committed)
            self.assertTrue(conn_fail.rolled_back)
            self.assertIn("Stock_Movement_Log", msg_fail)
            self.assertEqual(cursor_fail.fk_checks_history[-1], 1)

    def test_auto_backup_logs_errors_to_app_log_file(self):
        import importlib
        import logging
        import sys
        from database.auto_backup_worker import AutoBackupWorker

        with tempfile.TemporaryDirectory() as tmp:
            fake_logs_dir = os.path.join(tmp, "logs")
            expected_log_path = os.path.join(fake_logs_dir, "app.log")
            original_handlers = list(logging.getLogger().handlers)
            original_main = sys.modules.pop("main", None)
            old_excepthook = sys.excepthook
            try:
                with patch.object(sys, "argv", ["main.py"]), \
                     patch("database.base.get_external_path", return_value=fake_logs_dir):
                    main_mod = importlib.import_module("main")
                    self.assertEqual(main_mod.log_file_path, expected_log_path)

                    # Simulate settings_tab import NOT stripping handlers & auto-backup failure logging
                    class _FailingDB:
                        def create_multi_backup(self, paths, pwd, is_auto=True, max_auto_backups=5):
                            return False, "Exit_Locations: permission denied"

                    class _FakeStore:
                        def load_general(self):
                            return {
                                "auto_backup_enabled": True,
                                "auto_backup_interval": 0,
                                "backup_paths": [tmp],
                                "auto_backup_password": "",
                                "auto_backup_max_files": 5,
                            }

                    class _FakeDM:
                        db = _FailingDB()

                    class _OneShotWorker(AutoBackupWorker):
                        def _sleep_check(self, seconds):
                            self.running = False

                    with patch("database.auto_backup_worker.get_local_settings_store", return_value=_FakeStore()):
                        _OneShotWorker(_FakeDM()).run()

                    for h in logging.getLogger().handlers:
                        if hasattr(h, "flush"):
                            h.flush()

                    self.assertTrue(os.path.exists(expected_log_path))
                    with open(expected_log_path, encoding="utf-8") as log_fh:
                        content = log_fh.read()
                    self.assertIn("Auto-backup issue: Exit_Locations: permission denied", content)
            finally:
                for h in list(logging.getLogger().handlers):
                    if h not in original_handlers:
                        logging.getLogger().removeHandler(h)
                        h.close()
                for h in original_handlers:
                    if h not in logging.getLogger().handlers:
                        logging.getLogger().addHandler(h)
                sys.excepthook = old_excepthook
                if original_main is not None:
                    sys.modules["main"] = original_main


if __name__ == "__main__":
    unittest.main()
