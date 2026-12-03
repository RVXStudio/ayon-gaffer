import json
import imath
import qargparse
from abc import abstractmethod

import ayon_api

from ayon_core.pipeline import (
    Creator as NewCreator,
    CreatedInstance,
    CreatorError,
    load, publish,
)

from ayon_core.lib import (
    BoolDef
)

from ayon_gaffer.api import (
    get_root,
    imprint_container,
)
from ayon_gaffer.api.pipeline import (
    imprint,
    JSON_PREFIX,
    AYON_ATTR_GROUP_KEY,
)
from ayon_gaffer.api.nodes import (
    AyonPublishTask,
    RenderLayerNode,
)
from ayon_core.pipeline import AYON_INSTANCE_ID
from ayon_core.lib import filter_profiles

import ayon_gaffer.api.lib

import Gaffer

from ayon_core.lib import Logger

log = Logger.get_logger("ayon_gaffer.api.plugin")


def read(node):
    """Read all 'user' custom data on the node"""
    if "user" not in node:
        # No user attributes
        return {}

    data = {}
    if "ayon_attr_group" in node["user"]:
        data["_attr_groups_"] = True
        # we have some groups
        root_plug = node["user"]["ayon_attr_group"]
        for child in root_plug.children():
            group = child["name"].getValue()
            group_data = {}
            for key in child["value"].children():
                group_data[key["name"].getValue()] = key["value"].getValue()
            data[group] = group_data
    for plug in node["user"]:
        plug_name = plug.getName()
        if plug_name == "ayon_attr_group":
            continue
        data[plug_name] = plug.getValue()
    return data


class CreatorImprintReadMixin:
    """Mixin providing _read and _imprint methods to be used by Creators."""

    attr_prefix = "ayon_"
    op_attr_prefix = "openpype_"

    def _read(self, node: Gaffer.Node) -> dict:
        all_user_data = read(node)

        # Consider only data with the special attribute prefix
        # and strip off the prefix as for the resulting data

        def read_data_dict(in_data, node):
            ayon_data = {}
            for key, value in in_data.items():

                if key.startswith(self.attr_prefix):
                    prefix_len = len(self.attr_prefix)
                elif key.startswith(self.op_attr_prefix):
                    prefix_len = len(self.op_attr_prefix)
                else:
                    continue

                if isinstance(value, str) and value.startswith(JSON_PREFIX):
                    value = value[len(JSON_PREFIX):]  # strip off JSON prefix
                    value = json.loads(value)
                elif isinstance(value, str) and value == "<None>":
                    value = None

                key = key[prefix_len:]      # strip off prefix
                ayon_data[key] = value

            ayon_data["instance_id"] = node.fullName()
            if "creator_identifier" in ayon_data.keys():
                # if we have an openpye creator identifier, let's temporarily
                # make it an ayon one.
                creator_id = ayon_data["creator_identifier"]
                if ".openpype." in creator_id:
                    ayon_data["creator_identifier"] = creator_id.replace(
                        ".openpype.", ".ayon.")
            return ayon_data

        if all_user_data.get("_attr_groups_"):
            # we have groups
            ayon_data = {}
            for k, v in all_user_data.items():
                if k == "_attr_groups_":
                    continue
                if not isinstance(v, dict):
                    continue
                ayon_data[k] = read_data_dict(v, node)

            ayon_data["_attr_groups_"] = True

        else:
            ayon_data = read_data_dict(all_user_data, node)

        return ayon_data

    def _imprint(self, node: Gaffer.Node, data: dict):
        # Instance id is the node's unique full name so we don't need to
        # imprint as data. This makes it so that duplicating a node will
        # correctly detect it as a new unique instance.
        data.pop("instance_id", None)

        # Prefix all keys
        ayon_data = {}
        for key, value in data.items():
            key = f"{self.attr_prefix}{key}"
            ayon_data[key] = value

        imprint(node, ayon_data)


class GafferCreatorError(CreatorError):
    pass


class GafferCreatorBase(NewCreator, CreatorImprintReadMixin):
    """Base class for single node Creators in Gaffer.

    Child classes must implement `_create_node` to define the node to be
    Created. Aside of that everything should already be handled by the base
    class but can be overridden for special cases.

    """
    default_variants = ["Main"]
    selected_nodes = []
    strip_task = True
    # the node type collect_instances looks for instances on
    node_type = Gaffer.Node

    @abstractmethod
    def _create_node(self,
                     product_name: str,
                     pre_create_data: dict,
                     script: Gaffer.ScriptNode,
                     instance=None) -> Gaffer.Node:
        """Create the relevant node type for the instance.

        This only gets called on Create, update is handled automatically by
        updating imprinted data on this node.

        Arguments:
            product_name (str): The product name to be created. Usually used for
                the node's name.
            pre_create_data (dict): The `pre_create_data` of the `create` call
                of this Creator.
            script (Gaffer.ScriptNode): The ScriptNode to use as a root for the
                created node(s)
            instance (None or Ayon Instance obj): The instance that the node being
                crated for.

        Returns:
            Gaffer.Node: The created node.

        """
        pass

    def set_selected_nodes(self, pre_create_data, script):
        if pre_create_data.get("use_selection"):
            self.selected_nodes = script.selection()
            if len(self.selected_nodes) == 0:
                raise GafferCreatorError("Creator error: No nodes selected")

        else:
            self.selected_nodes = []

    def create_nice_label(self, instance_data):
        product_name = instance_data["productName"]

        return f"{product_name}"
    
    def create(self, product_name, instance_data, pre_create_data):
        instance_data.update({
            "id": AYON_INSTANCE_ID,
            "productName": product_name
        })

        if self.strip_task:
            # strip out the task
            instance_data["task"] = None

        script = get_root()
        assert script, "Must have a gaffer scene script as root"

        # populate self.selecte_nodes
        self.set_selected_nodes(pre_create_data, script)

        # Register the CreatedInstance
        instance = CreatedInstance(
            product_type=self.product_type,
            product_name=product_name,
            data=instance_data,
            creator=self,
        )
        data = instance.data_to_store()

        # Create a box node for publishing
        node = self._create_node(product_name, pre_create_data, script, instance=instance)

        self._imprint(node, data)

        # Insert the transient data
        instance.transient_data["node"] = node
        #new_label = self.create_nice_label(instance.data)
        #instance.data["label"] = new_label

        node.setName(self._get_node_name(product_name, instance))

        self._add_instance_to_context(instance)

        return instance

    def _get_node_name(self, product_name, instance):
        folder_name = instance.data["folderPath"].split("/")[-1]
        return f"{product_name}_{folder_name}"

    def collect_instances(self):

        script = get_root()
        assert script, "Must have a gaffer scene script as root"
        if hasattr(self, "deprecated_identifiers"):
            identifiers = [self.identifier] + self.deprecated_identifiers
        else:
            identifiers = [self.identifier]
        for node in script.children(self.node_type):
            data = self._read(node)
            if data.get("creator_identifier") not in identifiers:
                continue

            # TODO: I need to understand better how tasks work after the
            # ayon_core move
            # if there is not task, we need it to be None, instead of ""
            task = data.get("task")
            if task is not None and task == "":
                data["task"] = None
            # Add instance
            created_instance = CreatedInstance.from_existing(data, self)

            # Collect transient data
            created_instance.transient_data["node"] = node
            # new_label = self.create_nice_label(created_instance.data)
            # created_instance.data["label"] = new_label
            # new_label = f"{product_name} [{folder_path.split('/')[-1]}]"
            # instance.data["label"] = new_label

            self._add_instance_to_context(created_instance)

    def update_instances(self, update_list):
        for created_inst, _changes in update_list:
            new_data = created_inst.data_to_store()
            box = created_inst.transient_data["node"]
            self._imprint(box, new_data)

    def remove_instances(self, instances):
        for instance in instances:
            # Remove the tool from the scene

            node = instance.transient_data["node"]
            if node:
                parent = node.parent()
                parent.removeChild(node)
                del node

            # Remove the collected CreatedInstance to remove from UI directly
            self._remove_instance_from_context(instance)

    def get_pre_create_attr_defs(self):
        return [
            BoolDef(
                "use_selection",
                default=False,
                label="Use selection"
            )
        ]


def is_legacy_render_instance(instance):
    """Whether the instance comes from a legacy AyonPublishTask setup, see
    `LegacyRenderPublishMixin`."""
    return "parent_publish_node" in instance.transient_data


class LegacyRenderPublishMixin:
    """DEPRECATED: support for the pre 0.5.18 way of render publishing.

    There an AyonPublishTask node carried the folder and task, and an
    instance was made for each RenderLayer node upstream of it. The layer's
    own instance data is imprinted in a group, named after the publish
    node's full name, under the layer's `user.ayon_attr_group` plug, so one
    layer can feed several publish nodes.

    Now a RenderLayer node is the instance itself. This mixin keeps old
    scripts publishing for a while: legacy instances can be collected,
    updated and removed, but not created.

    To be used together with `CreatorImprintReadMixin` on a Creator.
    Legacy instances have the publish node in
    `transient_data["parent_publish_node"]`, see `is_legacy_render_instance`.
    """

    def _is_new_style_render_layer(self, layer, identifiers):
        """Whether the layer is an instance itself (the new way), in which
        case it isn't collected again through a publish node."""
        data = self._read(layer)
        return (
            not data.get("_attr_groups_")
            and data.get("creator_identifier") in identifiers
        )

    def _layer_imprint(
        self, node: Gaffer.Node, data: dict, publish_node: Gaffer.Node
    ):
        # Instance id is derived from the node names, don't imprint it
        data.pop("instance_id", None)

        # Prefix all keys
        ayon_data = {}
        for key, value in data.items():
            key = f"{self.attr_prefix}{key}"
            ayon_data[key] = value

        imprint(node, ayon_data, group=publish_node.fullName())

    def _collect_legacy_instances(self, identifiers):
        script = get_root()
        assert script, "Must have a gaffer scene script as root"
        project_name = self.create_context.get_current_project_name()

        for publish_node in script.children(AyonPublishTask):
            data = self._read(publish_node)
            if data.get("creator_identifier") not in identifiers:
                continue

            folder_path = data.get("folderPath")
            folder = ayon_api.get_folder_by_path(project_name, folder_path)
            if folder is None:
                self.log.warning(
                    f"Skipping {publish_node.fullName()}, folder "
                    f"'{folder_path}' not found in project {project_name}.")
                continue

            layers = [
                layer
                for layer in Gaffer.NodeAlgo.upstreamNodes(
                    publish_node, RenderLayerNode)
                if not self._is_new_style_render_layer(layer, identifiers)
            ]
            if not layers:
                continue

            self.log.warning(
                f"{publish_node.fullName()} uses the deprecated "
                "AyonPublishTask render publishing. Use RenderLayer nodes "
                "as instances instead.")

            for layer in layers:
                instance = self._create_legacy_instance(
                    project_name, folder, data, publish_node, layer)
                self._add_instance_to_context(instance)

        self._clean_legacy_layer_imprints()

    def _create_legacy_instance(
        self, project_name, folder, publish_data, publish_node, layer
    ):
        layer_name = layer["layer_name"].getValue().strip()
        folder_path = publish_data["folderPath"]

        layer_data = self._read(layer)
        if layer_data.get("_attr_groups_"):
            layer_data = layer_data.get(publish_node.fullName(), {})

        # folder and task always come from the publish node
        task_name = publish_data.get("task")
        task_entity = None
        if task_name:
            task_entity = ayon_api.get_task_by_name(
                project_name, folder["id"], task_name)

        # the variant follows the layer name
        product_name = self.get_product_name(
            project_name,
            folder,
            task_entity,
            layer_name,
        )

        context_data = {
            "folderPath": folder_path,
            "task": task_name,
            "variant": layer_name,
        }

        if layer_data.get("creator_identifier") is None:
            # first time this layer is collected for this publish node
            for key in ("label", "productName", "instance_id"):
                layer_data.pop(key, None)
            instance_data = dict(layer_data)
            instance_data.update(context_data)
            instance = CreatedInstance(
                product_type=self.product_type,
                product_name=product_name,
                data=instance_data,
                creator=self
            )
        else:
            layer_data.update(context_data)
            layer_data["productName"] = product_name
            # a layer can feed several publish nodes, keep the ids unique
            layer_data["instance_id"] = (
                f"{publish_node.fullName()}:{layer.fullName()}")
            instance = CreatedInstance.from_existing(layer_data, self)

        instance.transient_data["node"] = layer
        instance.transient_data["parent_publish_node"] = publish_node
        instance.data["label"] = f"{product_name} [{folder_path}]"
        return instance

    def _update_legacy_instance(self, instance):
        # the layer node gets the instance data, the publish node gets the
        # folder and task, since those are shared by all its layers
        layer = instance.transient_data["node"]
        publish_node = instance.transient_data["parent_publish_node"]
        new_data = instance.data_to_store()

        publish_node_data = {
            key: new_data.pop(key) for key in ("folderPath", "task")
        }
        self._layer_imprint(layer, new_data, publish_node)

        self._imprint(publish_node, publish_node_data)
        Gaffer.Metadata.registerValue(
            publish_node,
            "annotation:user:text",
            publish_node_data["folderPath"]
        )
        Gaffer.Metadata.registerValue(
            publish_node,
            "annotation:user:color",
            imath.Color3f(0.150000006, 0.25999999, 0.25999999)
        )

    def _remove_legacy_instances(self, instances):
        """Removing a legacy instance removes its publish node, and with it
        the instances of all layers feeding that publish node."""
        publish_nodes = []
        for instance in instances:
            publish_node = instance.transient_data["parent_publish_node"]
            if publish_node not in publish_nodes:
                publish_nodes.append(publish_node)

        for instance in list(self.create_context.instances):
            if (instance.get("creator_identifier") == self.identifier
                    and is_legacy_render_instance(instance)
                    and instance.transient_data["parent_publish_node"]
                    in publish_nodes):
                self._remove_instance_from_context(instance)

        for publish_node in publish_nodes:
            parent = publish_node.parent()
            if parent is not None:
                parent.removeChild(publish_node)

    def _clean_legacy_layer_imprints(self):
        """Remove imprinted groups for publish nodes a layer no longer
        feeds into."""
        layers = []
        for instance in list(self.create_context.instances):
            if (instance.get("creator_identifier") == self.identifier
                    and is_legacy_render_instance(instance)):
                layer = instance.transient_data["node"]
                if layer not in layers:
                    layers.append(layer)

        for layer in layers:
            if AYON_ATTR_GROUP_KEY not in layer["user"]:
                continue
            downstream = {
                node.fullName()
                for node in Gaffer.NodeAlgo.downstreamNodes(
                    layer, AyonPublishTask)
            }
            group_plug = layer["user"][AYON_ATTR_GROUP_KEY]
            for child in list(group_plug.children()):
                group_name = child["name"].getValue()
                if group_name not in downstream:
                    log.info(
                        f"Cleaning out group [{group_name}] on "
                        f"{layer.fullName()}")
                    group_plug.removeChild(child)


class PlugSettingsMixin:
    def apply_plug_settings(self, node):
        # print("Applygin plug from settings")
        ayon_gaffer.api.lib.set_plugs_from_settings(node, self.plugs)


class GafferLoaderBase(load.LoaderPlugin):
    def set_node_color(self, node, context):
        product_type = context["product"].get("productType", "")
        ayon_gaffer.api.lib.set_node_color_from_settings(node, product_type)

    def add_node_to_graph(self, node):
        """
        Add the given node to the newest visible graph editor, if there is no
        visible graph editor use the newest hidden; if there is no grapheditor
        whatsoever just add it to the scriptroot
        """
        import GafferUI
        script = get_root()
        sw = GafferUI.ScriptWindow.acquire(script)

        layout = sw.getLayout()
        graphEditors = [e for e in layout.editors() if isinstance(
            e, GafferUI.GraphEditor)]
        visibleGraphEditors = [e for e in graphEditors if e.visible()]

        if len(visibleGraphEditors) == 0:
            if len(graphEditors) == 0:
                graph_editor = None
            else:
                # use all
                graph_editor = graphEditors[0]
        else:
            graph_editor = visibleGraphEditors[0]

        if graph_editor is None:
            viewedNode = script
        else:
            viewedNode = graph_editor.graphGadget().getRoot()
        viewedNode.addChild(node)


class GafferExtractorPlugin(publish.Extractor):
    """Base class for extract plugins."""
    settings_category = "gaffer"
    hosts = ["gaffer"]


class GafferImageLoaderBase(GafferLoaderBase, PlugSettingsMixin):

    node_name_template = None  # will be populated by settings
    use_udims = False

    @classmethod
    def get_options(cls, *args):
        return [
            qargparse.Enum(
                "udim_mode",
                label="UDIMs?",
                help=("When loading sequences, by default udims are used for"
                      " certain productType/productName profiles, this allows"
                      " to override that behaviour"),
                items=["<use settings>", "Load with UDIMs", "No UDIMs"],
                default=0
            )
        ]

    @classmethod
    def apply_settings(cls, project_settings):
        super(GafferImageLoaderBase, cls).apply_settings(project_settings)

        try:
            # check if we can import GafferArnold -> is Arnold loaded?
            import GafferArnold  # noqa
        except ModuleNotFoundError:
            # if not we just disable this loader quietly
            print("GafferArnold not available; disable GafferLoadImageAiImage")
            cls.enabled = False

    def set_up_node(self, name, namespace, node, context):
        '''
        Set up the node - add it to the script node, set it's name and color
        and apply plug settings
        '''
        node.setName(self._get_node_name(context))

        self.add_node_to_graph(node)
        self.set_node_color(node, context)

        self.apply_plug_settings(node)

        imprint_container(node,
                          name=name,
                          namespace=namespace,
                          context=context,
                          loader=self.__class__.__name__)

        # store the use_udims value on the node so we can use it when we update
        # the node
        imprint(node, {"use_udims": self.use_udims})

    def _get_node_name(self, context):
        return ayon_gaffer.api.lib.node_name_from_template(
            self.node_name_template, context)

    def prepare_image_path(self, context, options=None, node=None):
        """
        Since the paths from the representations are just the first frame
        we need to check if this is a sequence we are loading and if so
        we need to format it with hash padding for gaffer.

        However if UDIM loading is set to true (profiles in settings or
        override in options) we don't use padding, but use "<UDIM>"instead.
        """
        path = self.filepath_from_context(context)
        # first check the options
        if options is None:
            # we don't have any options, so this is coming from an update!
            if node is None:
                raise RuntimeError(f"No node given and no options! What should"
                                   " I do with that?")

            if "use_udims" in node["user"]:
                self.use_udims = node["user"]["use_udims"].getValue()
            else:
                self.log.warning(f"I can't find 'use_udims' on the node, "
                                 "assuming False")
                self.use_udims = False
        else:
            # the options are a dictionary, so we are loading!
            udim_mode = options.get("udim_mode", "<use settings>")
            self.log.warning(f"um: {udim_mode}")
            if udim_mode == "<use settings>":
                product_type = context["product"]["productType"]
                product_name = context["product"]["name"]
                selected_profile = filter_profiles(
                    self.udim_profiles,
                    {
                        'product_type': product_type,
                        'product_name': product_name
                    },
                )
                if selected_profile is None:
                    # no profile
                    self.use_udims = False
                else:
                    self.use_udims = selected_profile["use_udims"]
            elif udim_mode == "Load with UDIMs":
                self.use_udims = True
            elif udim_mode == "No UDIMs":
                self.use_udims = False
            else:
                raise RuntimeError(
                    f"Encoutered a weird udim mode: [{udim_mode}]")
        self.log.info(f"use_udims: {self.use_udims}")

        seq = ayon_gaffer.api.utils.get_pyseq_sequence(path)
        if len(seq) > 1:
            padding = seq._get_padding()
            hash_padding = int(padding[1:-1])*"#"  # convert %04d to ####
            if self.use_udims:
                self.log.info("Sequence, replacing padding with '<UDIM>'")
                out_path = "{}<UDIM>{}".format(
                    seq.format(f"%D%h"), seq.format("%t"))
            else:
                self.log.info("Sequence, replacing padding with '#'")
                out_path = seq.format(f"%D%h{hash_padding}%t")
        else:
            # we take the path of the first item since if we simply do
            # seq.path() the default behaviour of pyseq is to have the format
            # (if there are frames) file.start-end.ext, which we don't want if
            # there is a single file here.
            out_path = seq[0].path
        return out_path.replace("\\", "/")

    def remove(self, container):
        node = container["_node"]

        parent = node.parent()
        parent.removeChild(node)

    def switch(self, container, context):
        self.update(container, context)

    def set_node_colorspace(self, colorspace_plug, context, filepath):
        from GafferImageUI import OpenColorIOTransformUI
        # import GafferUI

        project_name = context["project"]["name"]
        representation = context["representation"]

        colorspace = (ayon_gaffer.api.
                      colorspace.get_representation_colorspace_data(
                        project_name, representation, filepath
                      ))

        if colorspace:
            # check if the selected colorspace exists!
            available = OpenColorIOTransformUI.colorSpacePresetValues(
                    colorspace_plug)
            if colorspace not in available:
                error = (f"Colorspace [{colorspace}] does not exist on plug "
                         f"[{colorspace_plug.node().getName()}."
                         f"{colorspace_plug.getName()}]")
                self.log.error(error)
                # dlg = GafferUI.ErrorDialogue(
                #     "Load image error",
                #     error)
                # dlg.waitForButton()
                # dlg.close()
                return
            self.log.info(f"Setting colorspace to {colorspace}")
            colorspace_plug.setValue(colorspace)
            ayon_gaffer.api.pipeline.imprint(
                colorspace_plug.node(),
                {"db_colorspace": colorspace})
        else:
            self.log.warning(
                f"No colorspace for {colorspace_plug.node().getName()}")
