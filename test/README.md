# Test Suite

Automated unit and integration tests for StockLam / MODERNSTOCK / TASHKHISS.

## Files

- `__init__.py`: Package marker for Python test discovery.
- `test_ai_forecasting.py`: Tests for AI consumption forecasting utilities.
- `test_backup_manager.py`: Tests for CSV/Excel/multi-path backup error propagation, empty table snapshot clearing, schema column matching, temporal normalization, and atomic rollback on restore failure.
- `test_billing_manual_lines.py`: Tests for manual text lines and barcode billing behavior.
- `test_billing_unit_price_ttc.py`: Tests for TTC unit price calculations in billing transfers.
- `test_branding.py`: Tests for brand registry, aliases, `tashkhiss` assets, PyInstaller brand resolution, and branded UI metadata.
- `test_dci.py`: Tests for DCI manager CRUD, optional product linkage, dialog validation, and `BatchesTab` searchable DCI filter.
- `test_dispatch_search.py`: Tests for `DispatchTab` name search, AZERTY barcode input handling, and scan timer behavior.
- `test_environment_setup.py`: Tests for database environment safety guards and logging setup.
- `test_exit_locations.py`: Tests for exit locations CRUD, mandatory consumption/waste validation, traceability display, and movement log persistence.
- `test_inventory_count_manager.py`: Tests for physical inventory count manager logic.
- `test_inventory_count_ui.py`: Tests for physical inventory count UI dialogs and interactions.
- `test_inventory_mobile_api.py`: Tests for mobile inventory REST API endpoints and discovery.
- `test_startup_checks.py`: Tests for startup checks, database retry handling, and auto-backup worker behavior.
- `test_ui_formatting.py`: Tests for UI quantity and money formatting helpers.
