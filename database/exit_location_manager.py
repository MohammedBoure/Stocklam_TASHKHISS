# database/exit_location_manager.py

import mysql.connector
import logging
from typing import Dict, List, Optional

from .system_logger import log_methods


@log_methods()
class ExitLocationManager:
    """Gestion des lieux de sortie (Exit_Locations) pour tracer la destination du stock consommé ou mis au rebut."""

    def __init__(self, db_instance):
        self.db = db_instance

    def add_exit_location(self, name: str, description: Optional[str] = None) -> Optional[int]:
        """Ajoute un nouveau lieu de sortie actif."""
        clean_name = (name or "").strip()
        if not clean_name:
            return None
        clean_desc = (description or "").strip() or None

        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO Exit_Locations (Location_Name, Description, Is_Active)
                    VALUES (%s, %s, TRUE)
                    """,
                    (clean_name, clean_desc),
                )
                exit_location_id = cursor.lastrowid
                logging.info(f"Exit Location '{clean_name}' added with ID {exit_location_id}.")
                return exit_location_id
        except mysql.connector.Error as err:
            if err.errno == 1062:
                logging.warning(f"Exit Location '{clean_name}' already exists.")
            else:
                logging.error(f"Database error while adding exit location '{clean_name}': {err}")
            return None

    def update_exit_location(
        self,
        exit_location_id: int,
        name: str,
        description: Optional[str] = None,
    ) -> bool:
        """Met à jour le nom et la description d'un lieu de sortie."""
        clean_name = (name or "").strip()
        if not clean_name:
            return False
        clean_desc = (description or "").strip() or None

        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    UPDATE Exit_Locations
                    SET Location_Name = %s, Description = %s
                    WHERE Exit_Location_ID = %s
                    """,
                    (clean_name, clean_desc, exit_location_id),
                )
                if cursor.rowcount > 0:
                    logging.info(f"Exit Location {exit_location_id} updated to '{clean_name}'.")
                    return True
                return False
        except mysql.connector.Error as err:
            if err.errno == 1062:
                logging.warning(f"Exit Location '{clean_name}' already exists.")
                return False
            logging.error(f"Error updating exit location {exit_location_id}: {err}")
            raise

    def set_active_status(self, exit_location_id: int, is_active: bool) -> bool:
        """Active ou désactive un lieu de sortie (suppression logique)."""
        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE Exit_Locations SET Is_Active = %s WHERE Exit_Location_ID = %s",
                    (bool(is_active), exit_location_id),
                )
                if cursor.rowcount > 0:
                    status = "activated" if is_active else "deactivated"
                    logging.info(f"Exit Location {exit_location_id} status set to {status}.")
                    return True
                return False
        except mysql.connector.Error as err:
            logging.error(f"Error changing status for exit location {exit_location_id}: {err}")
            raise

    def get_all_exit_locations(self, include_inactive: bool = False) -> List[Dict]:
        """Récupère les lieux de sortie (actifs uniquement par défaut)."""
        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                query = "SELECT * FROM Exit_Locations"
                if not include_inactive:
                    query += " WHERE Is_Active = TRUE"
                query += " ORDER BY Location_Name"
                cursor.execute(query)
                locations = cursor.fetchall()
                logging.info(f"Fetched {len(locations)} exit locations.")
                return locations
        except mysql.connector.Error as err:
            logging.error(f"Error fetching exit locations: {err}")
            raise

    def get_exit_location_by_id(self, exit_location_id: int) -> Optional[Dict]:
        """Récupère un lieu de sortie par son identifiant."""
        try:
            with self.db.get_db_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute(
                    "SELECT * FROM Exit_Locations WHERE Exit_Location_ID = %s",
                    (exit_location_id,),
                )
                return cursor.fetchone()
        except mysql.connector.Error as err:
            logging.error(f"Error fetching exit location {exit_location_id}: {err}")
            return None
