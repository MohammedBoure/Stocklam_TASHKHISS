# ui/widgets/master_data/exit_locations_tab.py

import logging
import qtawesome as qta
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .dialogs import ExitLocationDialog


class ExitLocationsTab(QWidget):
    """Onglet de gestion des lieux de sortie (Lieux de Sortie / Destinations de consommation et rebut)."""

    def __init__(self, manager):
        super().__init__()
        self.manager = manager
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # --- Toolbar ---
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("exit_locations_search")
        self.search_input.setPlaceholderText("Rechercher un lieu de sortie (nom ou description)...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumHeight(36)
        self.search_input.textChanged.connect(self.load_data)

        btn_refresh = QPushButton("Actualiser")
        btn_refresh.setObjectName("exit_locations_refresh_btn")
        btn_refresh.setIcon(qta.icon("fa5s.sync-alt", color="#334155"))
        btn_refresh.setIconSize(QSize(16, 16))
        btn_refresh.setMinimumHeight(36)
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.setStyleSheet(
            "QPushButton#exit_locations_refresh_btn { background-color: #FFFFFF; color: #334155; "
            "border: 1px solid #CBD5E1; border-radius: 6px; padding: 0 14px; font-weight: 600; }"
            "QPushButton#exit_locations_refresh_btn:hover { background-color: #F8FAFC; border-color: #94A3B8; }"
        )
        btn_refresh.clicked.connect(self.load_data)

        btn_add = QPushButton("Ajouter un lieu")
        btn_add.setObjectName("exit_locations_add_btn")
        btn_add.setIcon(qta.icon("fa5s.plus", color="#FFFFFF"))
        btn_add.setIconSize(QSize(16, 16))
        btn_add.setMinimumHeight(36)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet(
            "QPushButton#exit_locations_add_btn { background-color: #0E7471; color: #FFFFFF; "
            "border: none; border-radius: 6px; padding: 0 16px; font-weight: 600; }"
            "QPushButton#exit_locations_add_btn:hover { background-color: #0B5E5C; }"
        )
        btn_add.clicked.connect(self.open_add_dialog)

        toolbar.addWidget(self.search_input, 1)
        toolbar.addWidget(btn_refresh)
        toolbar.addWidget(btn_add)
        layout.addLayout(toolbar)

        # --- Table ---
        self.table = QTableWidget()
        self.table.setObjectName("exit_locations_table")
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "Lieu de Sortie", "Description", "Statut"])

        self.table.setSortingEnabled(True)
        header = self.table.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setColumnHidden(0, True)

        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.verticalHeader().setFixedWidth(36)
        self.table.verticalHeader().setDefaultAlignment(Qt.AlignCenter)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setStyleSheet(
            "QTableWidget#exit_locations_table::item { padding: 4px 8px; }"
        )
        self.table.doubleClicked.connect(self.open_edit_dialog)
        self.table.itemSelectionChanged.connect(self._update_action_states)

        layout.addWidget(self.table)

        # --- Bottom Actions ---
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch()

        self.btn_edit = QPushButton("Modifier")
        self.btn_edit.setObjectName("exit_locations_edit_btn")
        self.btn_edit.setIcon(qta.icon("fa5s.edit", color="#334155"))
        self.btn_edit.setIconSize(QSize(16, 16))
        self.btn_edit.setMinimumHeight(34)
        self.btn_edit.setCursor(Qt.PointingHandCursor)
        self.btn_edit.setStyleSheet(
            "QPushButton#exit_locations_edit_btn { background-color: #FFFFFF; color: #334155; "
            "border: 1px solid #CBD5E1; border-radius: 6px; padding: 0 14px; font-weight: 600; }"
            "QPushButton#exit_locations_edit_btn:hover { background-color: #F8FAFC; border-color: #94A3B8; }"
            "QPushButton#exit_locations_edit_btn:disabled { background-color: #F1F5F9; color: #94A3B8; border-color: #E2E8F0; }"
        )
        self.btn_edit.clicked.connect(self.open_edit_dialog)

        self.btn_toggle = QPushButton("Désactiver")
        self.btn_toggle.setObjectName("exit_locations_toggle_btn")
        self.btn_toggle.setIcon(qta.icon("fa5s.ban", color="#B91C1C"))
        self.btn_toggle.setIconSize(QSize(16, 16))
        self.btn_toggle.setMinimumHeight(34)
        self.btn_toggle.setCursor(Qt.PointingHandCursor)
        self.btn_toggle.setStyleSheet(
            "QPushButton#exit_locations_toggle_btn { background-color: #FFFFFF; color: #B91C1C; "
            "border: 1px solid #FCA5A5; border-radius: 6px; padding: 0 14px; font-weight: 600; }"
            "QPushButton#exit_locations_toggle_btn:hover { background-color: #FEF2F2; }"
            "QPushButton#exit_locations_toggle_btn:disabled { background-color: #F1F5F9; color: #94A3B8; border-color: #E2E8F0; }"
        )
        self.btn_toggle.clicked.connect(self.toggle_status)

        actions.addWidget(self.btn_edit)
        actions.addWidget(self.btn_toggle)
        layout.addLayout(actions)

        self._update_action_states()
        self.load_data()

    def _create_item(self, text, align=Qt.AlignCenter, is_numeric=False):
        item = QTableWidgetItem()
        if is_numeric:
            try:
                item.setData(Qt.EditRole, float(str(text)))
            except (TypeError, ValueError):
                item.setText(str(text))
        else:
            item.setText(str(text) if text is not None else "")
        item.setTextAlignment(align)
        return item

    def _update_action_states(self):
        row = self.table.currentRow()
        has_sel = row >= 0
        self.btn_edit.setEnabled(has_sel)
        self.btn_toggle.setEnabled(has_sel)
        if has_sel:
            data = self.table.item(row, 0).data(Qt.UserRole)
            is_active = bool(data.get("Is_Active", True)) if data else True
            self.btn_toggle.setText("Désactiver" if is_active else "Activer")
            icon_name = "fa5s.ban" if is_active else "fa5s.check-circle"
            icon_color = "#B91C1C" if is_active else "#0E7471"
            self.btn_toggle.setIcon(qta.icon(icon_name, color=icon_color))

    def showEvent(self, event):
        super().showEvent(event)
        self.load_data()

    def load_data(self):
        if not self.manager:
            return
        try:
            self.table.setSortingEnabled(False)
            data = self.manager.get_all_exit_locations(include_inactive=True)
            search_txt = self.search_input.text().strip().lower()

            self.table.setRowCount(0)
            for item in data:
                name = str(item.get("Location_Name", "") or "")
                desc = str(item.get("Description", "") or "")
                if search_txt and search_txt not in name.lower() and search_txt not in desc.lower():
                    continue

                row = self.table.rowCount()
                self.table.insertRow(row)

                id_item = self._create_item(item["Exit_Location_ID"], is_numeric=True)
                id_item.setData(Qt.UserRole, item)
                self.table.setItem(row, 0, id_item)

                name_item = self._create_item(name, align=Qt.AlignLeft | Qt.AlignVCenter)
                is_active = bool(item.get("Is_Active", True))
                if not is_active:
                    name_item.setForeground(QColor("#94A3B8"))
                self.table.setItem(row, 1, name_item)

                desc_item = self._create_item(desc or "—", align=Qt.AlignLeft | Qt.AlignVCenter)
                if not is_active:
                    desc_item.setForeground(QColor("#94A3B8"))
                self.table.setItem(row, 2, desc_item)

                status_item = self._create_item("Actif" if is_active else "Inactif")
                status_item.setForeground(QColor("#0E7471" if is_active else "#94A3B8"))
                self.table.setItem(row, 3, status_item)

            self.table.setSortingEnabled(True)
            self._update_action_states()
        except Exception as e:
            logging.error(f"Erreur chargement lieux de sortie: {e}")

    def open_add_dialog(self):
        dialog = ExitLocationDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            if not data:
                return
            try:
                new_id = self.manager.add_exit_location(
                    name=data["Location_Name"],
                    description=data["Description"],
                )
                if new_id:
                    if not data.get("Is_Active", True):
                        self.manager.set_active_status(new_id, False)
                    self.load_data()
                else:
                    QMessageBox.warning(
                        self,
                        "Ajout impossible",
                        "Ce lieu de sortie existe déjà ou la saisie est invalide.",
                    )
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Échec de l'ajout : {e}")

    def open_edit_dialog(self):
        row = self.table.currentRow()
        if row < 0:
            return
        item_data = self.table.item(row, 0).data(Qt.UserRole)
        if not item_data:
            return

        dialog = ExitLocationDialog(self, item_data)
        if dialog.exec():
            new_data = dialog.get_data()
            if not new_data:
                return
            try:
                loc_id = item_data["Exit_Location_ID"]
                name_changed = new_data["Location_Name"] != (item_data.get("Location_Name") or "")
                desc_changed = new_data["Description"] != (item_data.get("Description") or None)
                if name_changed or desc_changed:
                    ok = self.manager.update_exit_location(
                        loc_id,
                        new_data["Location_Name"],
                        new_data["Description"],
                    )
                    if not ok:
                        QMessageBox.warning(
                            self,
                            "Modification impossible",
                            "Ce nom de lieu de sortie est déjà utilisé.",
                        )
                        return

                if bool(new_data["Is_Active"]) != bool(item_data.get("Is_Active", True)):
                    self.manager.set_active_status(loc_id, new_data["Is_Active"])

                self.load_data()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Échec de la modification : {e}")

    def toggle_status(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Sélection", "Veuillez sélectionner un lieu de sortie.")
            return
        item_data = self.table.item(row, 0).data(Qt.UserRole)
        if not item_data:
            return

        is_active = bool(item_data.get("Is_Active", True))
        target_state = not is_active
        action_label = "désactiver" if is_active else "activer"
        reply = QMessageBox.question(
            self,
            "Confirmation",
            f"Voulez-vous {action_label} le lieu de sortie '{item_data['Location_Name']}' ?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            try:
                self.manager.set_active_status(item_data["Exit_Location_ID"], target_state)
                self.load_data()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Échec de l'opération : {e}")
