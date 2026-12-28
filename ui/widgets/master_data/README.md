# Données de Base (`ui/widgets/master_data`)

Ce dossier regroupe les onglets et fenêtres modales de gestion des référentiels maîtres (produits, familles, unités, fournisseurs, fabricants, partenaires externes, automates, emplacements, motifs de rebut et lieux de sortie).

## Fichiers et Rôles

- **`master_data_tabs.py`** : Conteneur principal regroupant les onglets des données de base (`MasterDataTabs`).
- **`products_tab.py`** : Gestion du catalogue maître des produits (`ProductsTab`).
- **`product_families_tab.py`** : Gestion des familles de produits (`ProductFamiliesTab`).
- **`dci_tab.py`** : Gestion des DCI (`DCITab`) utilisées de manière optionnelle sur les produits et en filtre dans le stock.
- **`packaging_units_tab.py`** : Gestion des unités de conditionnement (`PackagingUnitsTab`).
- **`suppliers_tab.py`** : Gestion des fournisseurs (`SuppliersTab`).
- **`manufacturers_tab.py`** : Gestion des fabricants / marques (`ManufacturersTab`).
- **`external_partners_tab.py`** : Gestion des partenaires externes et sous-traitants (`ExternalPartnersTab`).
- **`automates_tab.py`** : Gestion des automates de laboratoire (`AutomatesTab`).
- **`locations_tab.py`** : Gestion arborescente des emplacements de stockage (`LocationsTab`).
- **`location_types_manager.py`** : Dialogue de gestion des types d'emplacements (`LocationTypesManagerDialog`).
- **`waste_reasons_tab.py`** : Gestion des motifs de mise au rebut (`WasteReasonsTab`).
- **`exit_locations_tab.py`** : Gestion des lieux de sortie (`ExitLocationsTab`) utilisés lors de la consommation et du rebut pour la traçabilité.
- **`dialogs.py`** : Fenêtres modales réutilisables (`BaseDialog`, `ProductDialog`, `SupplierDialog`, `PartnerDialog`, `DCIDialog`, `ExitLocationDialog`, etc.).
