# ui/widgets/inventory/quick_actions.py

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
)
from ui.formatting import quantity_to_int
from .location_tree_combo import LocationTreeComboBox


class QuickTransferDialog(QDialog):
    """
    نافذة صغيرة للتحويل السريع (Transfert)
    تطلب: الوجهة + الكمية
    """
    def __init__(self, batch_data, location_manager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Transfert Rapide")
        self.setModal(True)
        self.resize(350, 200)

        layout = QVBoxLayout(self)

        # 1. عرض معلومات المنتج واللوت
        info_text = (
            f"<b>Produit :</b> {batch_data.get('Product_Name')}<br>"
            f"<b>Lot :</b> {batch_data.get('Lot_Number')}<br>"
            f"<b>Lieu Actuel :</b> {batch_data.get('Location_Name')}"
        )
        layout.addWidget(QLabel(info_text))

        # 2. نموذج الإدخال
        form = QFormLayout()

        self.dest_combo = LocationTreeComboBox(location_manager)
        self.dest_combo.setPlaceholderText("Sélectionner la destination...")
        form.addRow("Vers (Destination):", self.dest_combo)

        self.qty_spin = QSpinBox()
        max_qty = quantity_to_int(batch_data.get('Quantity_Current', 0))
        self.qty_spin.setRange(1, max(1, max_qty))
        self.qty_spin.setValue(1)
        self.qty_spin.setSuffix("")
        self.qty_spin.setStyleSheet("font-weight: bold; font-size: 14px;")
        form.addRow("Quantité:", self.qty_spin)

        layout.addLayout(form)

        # 3. الأزرار (OK / Cancel)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        """إرجاع البيانات المدخلة"""
        return {
            'dest_id': self.dest_combo.get_current_location_id(),
            'qty': self.qty_spin.value()
        }


class QuickConsumeDialog(QDialog):
    """
    نافذة الاستهلاك السريع (Consommation)
    تطلب: الكمية + مكان الخروج الإلزامي
    """
    def __init__(self, batch_data, parent=None, exit_locations=None):
        super().__init__(parent)
        self.setWindowTitle("Consommation / Sortie de Stock")
        self.setModal(True)
        self.resize(390, 220)
        self.exit_locations = list(exit_locations or [])

        layout = QVBoxLayout(self)

        # 1. معلومات
        info_text = (
            f"<b>Sortie de Stock (Consommation)</b><br>"
            f"{batch_data.get('Product_Name')} (Lot: {batch_data.get('Lot_Number')})"
        )
        layout.addWidget(QLabel(info_text))

        # 2. الكمية + مكان الخروج الإلزامي
        form = QFormLayout()
        self.qty_spin = QSpinBox()
        max_qty = quantity_to_int(batch_data.get('Quantity_Current', 0))
        self.qty_spin.setRange(1, max(1, max_qty))
        self.qty_spin.setValue(1)
        self.qty_spin.setMinimumHeight(32)
        self.qty_spin.setStyleSheet("font-weight: bold; font-size: 14px; color: #c0392b;")
        form.addRow("Quantité à sortir * :", self.qty_spin)

        self.exit_loc_combo = QComboBox()
        self.exit_loc_combo.setMinimumHeight(32)
        self.exit_loc_combo.addItem("-- Sélectionner un lieu de sortie --", None)
        for loc in self.exit_locations:
            self.exit_loc_combo.addItem(loc.get('Location_Name', ''), loc.get('Exit_Location_ID'))
        form.addRow("Lieu de Sortie * :", self.exit_loc_combo)

        layout.addLayout(form)

        if not self.exit_locations:
            lbl_empty = QLabel(
                "Aucun lieu de sortie actif. Ajoutez-en dans Données de Base > Lieux de Sortie."
            )
            lbl_empty.setWordWrap(True)
            lbl_empty.setStyleSheet("color: #B91C1C; font-size: 12px;")
            layout.addWidget(lbl_empty)

        # 3. الأزرار
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_btn = buttons.button(QDialogButtonBox.Ok)
        if ok_btn:
            ok_btn.setText("Valider la sortie")
        cancel_btn = buttons.button(QDialogButtonBox.Cancel)
        if cancel_btn:
            cancel_btn.setText("Annuler")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self):
        if self.exit_loc_combo.currentData() is None:
            QMessageBox.warning(
                self,
                "Lieu de sortie requis",
                "Veuillez sélectionner le lieu de sortie avant de valider la consommation."
                if self.exit_locations
                else "Aucun lieu de sortie actif n'est configuré. Ajoutez-en dans Données de Base > Lieux de Sortie.",
            )
            self.exit_loc_combo.setFocus()
            return
        super().accept()

    def get_qty(self):
        return self.qty_spin.value()

    def get_exit_location_id(self):
        return self.exit_loc_combo.currentData()
