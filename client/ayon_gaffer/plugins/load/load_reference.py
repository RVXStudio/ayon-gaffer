from ayon_core.pipeline import (
    get_representation_path,
    get_current_context,
)
from ayon_core.lib import filter_profiles

from ayon_gaffer.api import get_root, imprint_container
import ayon_gaffer.api.lib
import ayon_gaffer.api.plugin

import Gaffer


class GafferLoadReference(ayon_gaffer.api.plugin.GafferLoaderBase):
    """Reference a gaffer scene"""

    product_types = ["gafferNodes"]
    representations = ["gfr"]

    label = "Reference Gaffer Scene"
    order = -10
    icon = "code-fork"
    color = "orange"
    node_class = Gaffer.Reference

    # Applied from settings
    node_name_template = "{product[name]}"
    node_name_profiles = []

    def load(self, context, name, namespace, data):

        script = get_root()

        path = self.filepath_from_context(context).replace("\\", "/")

        node_name = self._get_node_name(context)
        reference = self.node_class(node_name)
        script.addChild(reference)
        reference.load(path)

        self.set_node_color(reference, context)

        imprint_container(reference,
                          name=name,
                          namespace=namespace,
                          context=context,
                          loader=self.__class__.__name__)

    def _get_node_name(self, context):
        """Resolve the node name from the matching profile, falling back to
        the default node name template."""
        template = self.node_name_template
        product_type = context["product"]["productType"]
        task_name = get_current_context().get("task_name") or ""

        profile = filter_profiles(
            self.node_name_profiles,
            {"product_type": product_type, "task_name": task_name},
            keys_order=["product_type", "task_name"],
            logger=self.log
        )
        if profile and profile.get("node_name_template"):
            template = profile["node_name_template"]

        if not template:
            return context["product"]["name"]

        return ayon_gaffer.api.lib.node_name_from_template(template, context)

    def switch(self, container, context):
        self.update(container, context)

    def update(self, container, context):
        path = get_representation_path(context["representation"])
        path = path.replace("\\", "/")

        # This is where things get tricky - do we just remove the node
        # completely and replace it with a new one? For now we do. Preferably
        # however we would have it like a 'reference' so that we can just
        # update the loaded 'box' or 'contents' to the new one.
        node: Gaffer.Reference = container["_node"]
        node.load(path)

        # Update the imprinted representation
        node["user"]["representation"].setValue(
            str(context["representation"]["id"]))

    def remove(self, container):
        node = container["_node"]

        parent = node.parent()
        parent.removeChild(node)
