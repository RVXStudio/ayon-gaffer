import re

from pydantic import validator
from ayon_server.exceptions import BadRequestException
from ayon_server.settings import (
    BaseSettingsModel,
    SettingsField,
    ensure_unique_names
)
from ayon_server.types import ColorRGBA_float


from .common import PlugModel, NodeModel


class ProductColorEntryModel(BaseSettingsModel):
    _layout = "expanded"
    name: str = SettingsField(
        title="Product type"
        )
    color: ColorRGBA_float = SettingsField(
        title="Color"
    )


class ColorSettings(BaseSettingsModel):
    _isGroup: bool = False
    color_list: list[ProductColorEntryModel] = SettingsField(
        title="Colors",
        default_factory=list
    )


class LoaderTemplateProfileModel(BaseSettingsModel):
    _layout = "expanded"
    product_type: list[str] = SettingsField(
        title="Imported product type",
        default_factory=list
    )
    task_name: list[str] = SettingsField(
        title="Current task",
        default_factory=list
    )
    node_name_template: str = SettingsField(
        default="",
        title="Node name template"
    )
    scenegraph_location_template: str = SettingsField(
        default="",
        title="Scenegraph location template"
    )
    auxiliary_transforms: list[str] = SettingsField(
        default_factory=list,
        title="Auxiliary transforms"
    )

    @validator('node_name_template')
    def only_one_hash_block(cls, value):
        """Ensures only one list is used."""

        res = re.findall(r'(#+)', value)
        if res is not None and len(res) > 1:
            raise BadRequestException(f"Only one set of # can be used.")

        return value


class ExtraNodesProfileModel(BaseSettingsModel):
    _layout = "expanded"
    product_type: list[str] = SettingsField(
        title="Imported product type",
        default_factory=list
    )
    product_name: list[str] = SettingsField(
        title="Imported product name",
        default_factory=list
    )
    extension: list[str] = SettingsField(
        title="Imported extension",
        default_factory=list,
        description="Without ."
    )
    nodes_list: list[NodeModel] = SettingsField(
        title="Extra nodes",
        description="Nodes to add after the loading and scengraph manipulation",
        default_factory=list
    )


class SimpleSceneLoadModel(BaseSettingsModel):
    enabled: bool = SettingsField(
        title="Enabled")

    node_name_template: str = SettingsField(
        title="Node name template"
        )


class AdvancedSceneLoadModel(BaseSettingsModel):
    enabled: bool = SettingsField(
        title="Enabled"
    )
    template_profiles: list[LoaderTemplateProfileModel] = SettingsField(
        title="SceneReader node name profiles",
        default_factory=list
    )
    extra_nodes_profiles: list[ExtraNodesProfileModel] = SettingsField(
        title="Extra nodes",
        default_factory=list
    )


class LoadSceneModel(BaseSettingsModel):
    enabled: bool = SettingsField(
        title="Enabled"
    )

    simple_loading: SimpleSceneLoadModel = SettingsField(
        title="Simple Loading",
        default_factory=SimpleSceneLoadModel)

    advanced_loading: AdvancedSceneLoadModel = SettingsField(
        title="Advanced Loading",
        default_factory=AdvancedSceneLoadModel
    )


class LoadReferenceNameProfileModel(BaseSettingsModel):
    _layout = "expanded"
    product_type: list[str] = SettingsField(
        title="Loaded product type",
        default_factory=list
    )
    task_name: list[str] = SettingsField(
        title="Current task",
        default_factory=list
    )
    node_name_template: str = SettingsField(
        default="",
        title="Node name template"
    )


class LoadReferenceModel(BaseSettingsModel):
    enabled: bool = SettingsField(
        title="Enabled"
    )
    node_name_template: str = SettingsField(
        default="{product[name]}",
        title="Default node name template",
        description=(
            "Used when no node name profile matches the loaded product "
            "type and current task."
        )
    )
    node_name_profiles: list[LoadReferenceNameProfileModel] = SettingsField(
        default_factory=list,
        title="Node name profiles",
        description=(
            "Pick the Reference node name template based on the loaded "
            "product type and the current task."
        )
    )


class LoadImageUdimProfiles(BaseSettingsModel):
    _layout = "expanded"
    product_type: list[str] = SettingsField(
        title="Loaded product type",
        default_factory=list
    )
    product_name: list[str] = SettingsField(
        title="Loaded product name",
        default_factory=list
    )
    use_udims: bool = SettingsField(
        title="Use udims"
    )


class LoadImageModel(BaseSettingsModel):
    enabled: bool = SettingsField(
        title="Enabled"
    )

    node_name_template: str = SettingsField(
        title="Node name template"
    )

    plugs: list[PlugModel] = SettingsField(
        default_factory=list,
        title="Plugs",
    )

    udim_profiles: list[LoadImageUdimProfiles] = SettingsField(
        default_factory=list,
        title="UDIM Profiles",
        description=("For what product type/name combo do we want to use "
                     " <UDIM> tags instead of frame numbers")
    )

    @validator("plugs")
    def ensure_unique_names(cls, value):
        """Ensure name fields within the lists have unique names."""
        ensure_unique_names(value)
        return value


class LoaderPluginsModel(BaseSettingsModel):
    product_colors: ColorSettings = SettingsField(
        default_factory=ColorSettings,
        title="Loaded products node color"
    )
    GafferLoadScene: LoadSceneModel = SettingsField(
        default_factory=LoadSceneModel,
        title="Load Scene"
    )

    GafferLoadReference: LoadReferenceModel = SettingsField(
        default_factory=LoadReferenceModel,
        title="Load Reference"
    )

    GafferLoadImageReader: LoadImageModel = SettingsField(
        default_factory=LoadImageModel,
        title="Load Image as Image (ImageReader)"
    )

    GafferLoadImageAiImage: LoadImageModel = SettingsField(
        default_factory=LoadImageModel,
        title="Load Image as Shader (aiImage)"
    )

    @validator("GafferLoadScene")
    def ensure_only_one_model(cls, value):
        adv = value.advanced_loading.enabled
        simpl = value.simple_loading.enabled
        if adv == simpl:
            raise BadRequestException(f"You need to pick either advanced or "
                                      "simple scene loading")
        return value


DEFAULT_LOADER_PLUGINS_SETTINGS = {
    "product_colors": {
        "color_list": [
            {
                "name": "model",
                "color": [0.82, 0.52, 0.12, 1.0],
            },
            {
                "name": "camera",
                "color": [0.53, 0.45, 0.96, 1.0],
            },
            {
                "name": "gafferNodes",
                "color": [0.2, 0.3, 0.4, 1.0],
            },
        ]
    },
    "GafferLoadScene": {
        "enabled": True,
        "simple_loading": {
            "enabled": False,
            "node_name_template": "{folder[name]}"
        },
        "advanced_loading": {
            "enabled": True,
            "template_profiles": [
                {
                    "product_type": ["model"],
                    "task_name": [],
                    "node_name_template": "{folder[fullname]}_{ext}",
                    "scenegraph_location_template": "{node}/geo",
                    "auxiliary_transforms": ["mat"]
                }
            ],
            "extra_nodes_profiles": []
        }
    },
    "GafferLoadReference": {
        "enabled": True,
        "node_name_template": "{product[name]}",
        "node_name_profiles": []
    },
    "GafferLoadImageReader": {
        "enabled": True,
        "node_name_template": "{folder[name]}_{ext}",
        "plugs": [],
        "udim_profiles": []
    },
    "GafferLoadImageAiImage": {
        "enabled": True,
        "node_name_template": "{folder[name]}_{ext}",
        "plugs": [],
        "udim_profiles": [{
            "product_type": ["image"],
            "product_name": ["^texture\."],
            "use_udims": True
        }]
    },
}
