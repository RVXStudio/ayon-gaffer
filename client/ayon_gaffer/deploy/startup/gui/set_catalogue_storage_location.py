import importlib
import inspect

import Gaffer
import GafferScene
import imath
import os

from ayon_core.settings import get_project_settings
from ayon_core.lib import Logger
from ayon_core.pipeline import get_current_project_name


log = Logger.get_logger("ayon_gaffer.set_catalogue_storage_location")

project_name = get_current_project_name()
settings = get_project_settings(project_name)

general_settings = settings["gaffer"].get("general", {})
catalogue_settings = general_settings.get("catalogue_storage", {})
catalogue_path = catalogue_settings.get("path")
log.info(f"Settingsss {catalogue_settings}")
if catalogue_settings.get("enabled", False) and catalogue_path is not None:
    log.info(f"Setting custom catalogue storage location [{catalogue_path}]")


    catalogue_dir = os.path.dirname(catalogue_path)
    # Only create the folder if it's a literal path; anything containing
    # Gaffer substitutions ($var, ${var}, #) is resolved by Gaffer at runtime.
    is_literal_path = not any(char in catalogue_dir for char in "$#")
    if is_literal_path and not os.path.isdir(catalogue_dir):
        try:
            os.makedirs(catalogue_dir, exist_ok=True)
            log.info(f"Created catalogue storage folder [{catalogue_dir}]")
        except OSError as exc:
            log.warning(
                f"Unable to create catalogue storage folder "
                f"[{catalogue_dir}]: {exc}")

    if os.path.isdir(catalogue_dir):
        Gaffer.Metadata.registerValue(
            GafferScene.Catalogue, "directory", "userDefault", catalogue_path)
