import os

import IECore
from ayon_gaffer.api.nodes import (
    AyonPublishTask,
    RenderLayerNode,
    RenderSettingsNode,
    Render2D
)
import ayon_gaffer.api.pipeline
from ayon_gaffer import GAFFER_HOST_DIR

import GafferDeadline


application = application  # noqa


IECore.registerRunTimeTyped(
    AyonPublishTask,
    typeName="AyonGaffer::AyonPublishTask"
)

IECore.registerRunTimeTyped(
    RenderLayerNode,
    typeName="AyonGaffer::RenderLayer"
)

IECore.registerRunTimeTyped(
    RenderSettingsNode,
    typeName="AyonGaffer::RenderSettings"
)
IECore.registerRunTimeTyped(
    Render2D,
    typeName="AyonGaffer::Render2D"
)


boxnode_path = os.path.join(GAFFER_HOST_DIR, "api", "nodes", "boxnodes")
ayon_gaffer.api.nodes.register_boxnode_path(boxnode_path)
ayon_gaffer.api.pipeline.register_boxnode_paths_from_settings()
# RenderLayer and Render2D nodes are created through the publisher's creators
ayon_gaffer.api.nodes.hide_boxnode_from_menu("RenderLayer")
ayon_gaffer.api.nodes.hide_boxnode_from_menu("Render2D")
ayon_gaffer.api.nodes.update_boxnode_menu(application)


ayon_gaffer.api.pipeline.DEADLINE_LIMIT_GROUPS = GafferDeadline.DeadlineTools.getLimitGroups()  # noqa
