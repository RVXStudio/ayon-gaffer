import Gaffer

from ayon_core.lib import BoolDef

from ayon_gaffer.api import plugin
from ayon_gaffer.api.nodes import RenderLayerNode
from ayon_gaffer.api.nodes.lib import BoxNodeManagerInstance


class CreateGafferRender(plugin.GafferCreatorBase):
    """Creates a RenderLayer node which is itself the publish instance"""
    identifier = "io.ayon.creators.gaffer.render"
    deprecated_identifiers = ["io.openpype.creators.gaffer.render"]
    label = "Render"
    product_type = "render"
    product_base_type = "render"
    description = "Farm rendering"
    icon = "fa5.film"
    strip_task = False
    # only RenderLayer nodes are instances, old AyonPublishTask nodes might
    # still carry this creator's identifier
    node_type = RenderLayerNode

    def get_instance_attr_defs(self):
        return [
            BoolDef(
                "farm_rendering",
                default=True,
                label="Farm rendering"
            )
        ]

    def _create_node(self,
                     product_name: str,
                     pre_create_data: dict,
                     script: Gaffer.ScriptNode,
                     instance=None) -> Gaffer.Node:
        node = BoxNodeManagerInstance.create(script, "RenderLayer", None)

        if (pre_create_data.get("use_selection", False)
                and len(self.selected_nodes) >= 1
                and "out" in self.selected_nodes[0]):
            node["in"].setInput(self.selected_nodes[0]["out"])

        node["layer_name"].setValue(instance.data["variant"])

        frame_start, frame_end, handle_start, handle_end = self._get_frame_range()
        node["frame_range"].setValue("layer_range")
        node["layer_range"]["x"].setValue(frame_start - handle_start)
        node["layer_range"]["y"].setValue(frame_end + handle_end)

        return node

    def _get_node_name(self, product_name, instance):
        folder_name = instance.data["folderPath"].split("/")[-1]
        return f"{folder_name}_{product_name}"

    def _get_frame_range(self):
        folder_entity = self.create_context.get_current_folder_entity()
        return (
            folder_entity["attrib"]["frameStart"],
            folder_entity["attrib"]["frameEnd"],
            folder_entity["attrib"]["handleStart"],
            folder_entity["attrib"]["handleEnd"],
        )

    def create_nice_label(self, instance_data):
        return f"{instance_data['productName']} [{instance_data['folderPath']}]"

    def update_instances(self, update_list):
        super().update_instances(update_list)
        for created_inst, _changes in update_list:
            node = created_inst.transient_data["node"]
            node["layer_name"].setValue(created_inst["variant"])
