from ayon_server.settings import (
    BaseSettingsModel,
    SettingsField,
)

from .loader_plugins import (
    LoaderPluginsModel,
    DEFAULT_LOADER_PLUGINS_SETTINGS
)


class CatalogueStorageModel(BaseSettingsModel):
    enabled: bool = SettingsField(
        title="Use custom catalogue storage path"
    )
    path: str = SettingsField(
        title="Path to catalogue storage"
    )

class GeneralSettingsModel(BaseSettingsModel):
    catalogue_storage: CatalogueStorageModel = SettingsField(
        title="Custom catalogue storage path",
        default_factory=CatalogueStorageModel
    )


DEFAULT_GENERAL_SETTINGS = {
    "catalogue_storage": {
        "enabled": False,
        "path": "/cache/gaffer-catalogues/${script:name}"
    }
}