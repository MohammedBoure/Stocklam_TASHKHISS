# ui/widgets/master_data/dci_tab.py

import logging
import qtawesome as qta
from PySide6.QtCore import Qt, QSize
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

from .dialogs import DCIDialog


class DCITab(QWidget):
    """Onglet de gestion des DCI (Dénomination Commune Internationale)."""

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
        self.search_input.setObjectName("dci_search")
        self.search_input.setPlaceholderText("Rechercher une DCI (nom ou description)...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumHeight(36)
        self.search_input.textChanged.connect(self.load_data)

        btn_refresh = QPushButton("Actualiser")
        btn_refresh.setObjectName("dci_refresh_btn")
        btn_refresh.setIcon(qta.icon("fa5s.sync-alt", color="#334155"))
        btn_refresh.setIconSize(QSize(16, 16))
        btn_refresh.setMinimumHeight(36)
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.setStyleSheet(
            "QPushButton#dci_refresh_btn { background-color: #FFFFFF; color: #334155; "
            "border: 1px solid #CBD5E1; border-radius: 6px; padding: 0 14px; font-weight: 600; }"
            "QPushButton#dci_refresh_btn:hover { background-color: #F8FAFC; border-color: #94A3B8; }"
        )
        btn_refresh.clicked.connect(self.load_data)

        btn_add = QPushButton("Ajouter une DCI")
        btn_add.setObjectName("dci_add_btn")
        btn_add.setIcon(qta.icon("fa5s.plus", color="#FFFFFF"))
        btn_add.setIconSize(QSize(16, 16))
        btn_add.setMinimumHeight(36)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet(
            "QPushButton#dci_add_btn { background-color: #0E7471; color: #FFFFFF; "
            "border: none; border-radius: 6px; padding: 0 16px; font-weight: 600; }"
            "QPushButton#dci_add_btn:hover { background-color: #0B5E5C; }"
        )
        btn_add.clicked.connect(self.open_add_dialog)

        toolbar.addWidget(self.search_input, 1)
        toolbar.addWidget(btn_refresh)
        toolbar.addWidget(btn_add)
        layout.addLayout(toolbar)

        # --- Table ---
        self.table = QTableWidget()
        self.table.setObjectName("dci_table")
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["ID", "Nom DCI", "Description"])

        self.table.setSortingEnabled(True)
        header = self.table.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnHidden(0, True)

        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.verticalHeader().setFixedWidth(36)
        self.table.verticalHeader().setDefaultAlignment(Qt.AlignCenter)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setStyleSheet("QTableWidget#dci_table::item { padding: 4px 8px; }")
        self.table.doubleClicked.connect(self.open_edit_dialog)
        self.table.itemSelectionChanged.connect(self._update_action_states)

        layout.addWidget(self.table)

        # --- Bottom Actions ---
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch()

        self.btn_edit = QPushButton("Modifier")
        self.btn_edit.setObjectName("dci_edit_btn")
        self.btn_edit.setIcon(qta.icon("fa5s.edit", color="#334155"))
        self.btn_edit.setIconSize(QSize(16, 16))
        self.btn_edit.setMinimumHeight(34)
        self.btn_edit.setCursor(Qt.PointingHandCursor)
        self.btn_edit.setStyleSheet(
            "QPushButton#dci_edit_btn { background-color: #FFFFFF; color: #334155; "
            "border: 1px solid #CBD5E1; border-radius: 6px; padding: 0 14px; font-weight: 600; }"
            "QPushButton#dci_edit_btn:hover { background-color: #F8FAFC; border-color: #94A3B8; }"
            "QPushButton#dci_edit_btn:disabled { background-color: #F1F5F9; color: #94A3B8; border-color: #E2E8F0; }"
        )
        self.btn_edit.clicked.connect(self.open_edit_dialog)

        self.btn_delete = QPushButton("Supprimer")
        self.btn_delete.setObjectName("dci_delete_btn")
        self.btn_delete.setIcon(qta.icon("fa5s.trash-alt", color="#B91C1C"))
        self.btn_delete.setIconSize(QSize(16, 16))
        self.btn_delete.setMinimumHeight(34)
        self.btn_delete.setCursor(Qt.PointingHandCursor)
        self.btn_delete.setStyleSheet(
            "QPushButton#dci_delete_btn { background-color: #FFFFFF; color: #B91C1C; "
            "border: 1px solid #FCA5A5; border-radius: 6px; padding: 0 14px; font-weight: 600; }"
            "QPushButton#dci_delete_btn:hover { background-color: #FEF2F2; }"
            "QPushButton#dci_delete_btn:disabled { background-color: #F1F5F9; color: #94A3B8; border-color: #E2E8F0; }"
        )
        self.btn_delete.clicked.connect(self.delete_dci)

        actions.addWidget(self.btn_edit)
        actions.addWidget(self.btn_delete)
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
        has_sel = self.table.currentRow() >= 0
        self.btn_edit.setEnabled(has_sel)
        self.btn_delete.setEnabled(has_sel)

    def showEvent(self, event):
        super().showEvent(event)
        self.load_data()

    def load_data(self):
        if not self.manager:
            return
        try:
            self.table.setSortingEnabled(False)
            dcis = self.manager.get_all_dcis()
            search_txt = self.search_input.text().strip().lower()

            self.table.setRowCount(0)
            for item in dcis:
                name = str(item.get("DCI_Name", "") or "")
                desc = str(item.get("Description", "") or "")
                if search_txt and search_txt not in name.lower() and search_txt not in desc.lower():
                    continue

                row = self.table.rowCount()
                self.table.insertRow(row)

                id_item = self._create_item(item["DCI_ID"], is_numeric=True)
                id_item.setData(Qt.UserRole, item)
                self.table.setItem(row, 0, id_item)
                self.table.setItem(row, 1, self._create_item(name, align=Qt.AlignLeft | Qt.AlignVCenter))
                self.table.setItem(row, 2, self._create_item(desc or "—", align=Qt.AlignLeft | Qt.AlignVCenter))

            self.table.setSortingEnabled(True)
            self._update_action_states()
        except Exception as e:
            logging.error(f"Erreur lors du chargement des DCI : {e}")

    def open_add_dialog(self):
        dialog = DCIDialog(parent=self)
        if dialog.exec():
            data = dialog.get_data()
            if not data:
                return
            try:
                new_id = self.manager.add_dci(data["DCI_Name"], data["Description"])
                if new_id:
                    self.load_data()
                else:
                    QMessageBox.warning(
                        self,
                        "Ajout impossible",
                        "Cette DCI existe déjà ou la saisie est invalide.",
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

        dialog = DCIDialog(parent=self, data=item_data)
        if dialog.exec():
            new_data = dialog.get_data()
            if not new_data:
                return
            try:
                ok = self.manager.update_dci(
                    item_data["DCI_ID"],
                    new_data["DCI_Name"],
                    new_data["Description"],
                )
                if ok:
                    self.load_data()
                else:
                    QMessageBox.warning(
                        self,
                        "Modification impossible",
                        "Ce nom de DCI est déjà utilisé.",
                    )
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Échec de la modification : {e}")

    def delete_dci(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Sélection", "Veuillez sélectionner une DCI à supprimer.")
            return
        item_data = self.table.item(row, 0).data(Qt.UserRole)
        if not item_data:
            return

        confirm = QMessageBox.question(
            self,
            "Confirmation",
            f"Supprimer la DCI '{item_data['DCI_Name']}' ?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            try:
                success, msg = self.manager.soft_delete_dci(item_data["DCI_ID"])
                if success:
                    self.load_data()
                else:
                    QMessageBox.warning(self, "Suppression impossible", msg)
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Erreur système : {e}")
