# database/dci_manager.py

import mysql.connector
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from .system_logger import log_methods


@log_methods()
class DCIManager:
    """Gestion de la table DCI (Dénomination Commune Internationale)."""

    def __init__(self, db_instance):
        self.db = db_instance

    def add_dci(self, name: str, description: Optional[str] = None) -> Optional[int]:
        """Ajoute une nouvelle DCI active."""
        clean_name = (name or "").strip()
        if not clean_name:
            return None
        clean_desc = (description or "").strip() or None

        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO DCI (DCI_Name, Description) VALUES (%s, %s)",
                    (clean_name, clean_desc),
                )
                dci_id = cursor.lastrowid
                logging.info(f"DCI '{clean_name}' added with ID {dci_id}.")
                return dci_id
        except mysql.connector.Error as err:
            if err.errno == 1062:
                logging.warning(f"DCI '{clean_name}' already exists (Duplicate entry).")
            else:
                logging.error(f"Database error while adding DCI '{clean_name}': {err}")
            return None

    def update_dci(
        self,
        dci_id: int,
        name: str,
        description: Optional[str] = None,
    ) -> bool:
        """Met à jour le nom et la description d'une DCI active."""
        clean_name = (name or "").strip()
        if not clean_name:
            return False
        clean_desc = (description or "").strip() or None

        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    UPDATE DCI
                    SET DCI_Name = %s, Description = %s
                    WHERE DCI_ID = %s AND Deleted_At IS NULL
                    """,
                    (clean_name, clean_desc, dci_id),
                )
                if cursor.rowcount > 0:
                    logging.info(f"DCI ID {dci_id} updated successfully.")
                    return True
                return False
        except mysql.connector.Error as err:
            if err.errno == 1062:
                logging.warning(f"DCI '{clean_name}' already exists.")
                return False
            logging.error(f"Error updating DCI {dci_id}: {err}")
            return False

    def get_all_dcis(self, include_deleted: bool = False) -> List[Dict]:
        """Récupère la liste des DCI triées par nom."""
        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                query = "SELECT * FROM DCI"
                if not include_deleted:
                    query += " WHERE Deleted_At IS NULL"
                query += " ORDER BY DCI_Name"
                cursor.execute(query)
                dcis = cursor.fetchall()
                logging.info(f"Fetched {len(dcis)} DCIs.")
                return dcis
        except mysql.connector.Error as err:
            logging.error(f"Error fetching DCIs: {err}")
            raise

    def soft_delete_dci(self, dci_id: int) -> Tuple[bool, str]:
        """Suppression logique d'une DCI. Refusée si liée à des produits actifs."""
        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT COUNT(*) FROM Products_Master
                    WHERE DCI_ID = %s AND Deleted_At IS NULL
                    """,
                    (dci_id,),
                )
                count = cursor.fetchone()[0]
                if count > 0:
                    logging.warning(f"Cannot delete DCI {dci_id}: Linked to {count} active products.")
                    return False, f"Suppression impossible : cette DCI est liée à {count} produit(s) actif(s)."

                cursor.execute(
                    "UPDATE DCI SET Deleted_At = %s WHERE DCI_ID = %s AND Deleted_At IS NULL",
                    (datetime.now(), dci_id),
                )
                if cursor.rowcount > 0:
                    logging.info(f"DCI {dci_id} soft deleted.")
                    return True, "DCI supprimée avec succès."
                return False, "DCI introuvable."
        except mysql.connector.Error as err:
            logging.error(f"Database error deleting DCI {dci_id}: {err}")
            return False, str(err)

    def reactivate_dci(self, dci_id: int) -> bool:
        """Réactive une DCI supprimée logiquement."""
        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE DCI SET Deleted_At = NULL WHERE DCI_ID = %s",
                    (dci_id,),
                )
                return cursor.rowcount > 0
        except mysql.connector.Error as err:
            logging.error(f"Error reactivating DCI {dci_id}: {err}")
            return False
