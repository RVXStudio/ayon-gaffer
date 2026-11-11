import os

import Gaffer
import GafferImage
import GafferDispatch
import imath

from ayon_core.lib import Logger

log = Logger.get_logger("ayon_gaffer.api.nodes.render_2d")


class Render2D(Gaffer.Box):

    # Last state of the "Open in external player" checkbox in the local
    # render dialog, remembered for the session
    _open_in_player = False

    def __init__(self, name="Render2D"):
        Gaffer.Box.__init__(self, name)

        self.addChild(Gaffer.StringPlug("localRender", defaultValue="localRender", flags=Gaffer.Plug.Flags.Default))
        self.addChild(
            Gaffer.StringPlug("readFromRender", defaultValue="readFromRender", flags=Gaffer.Plug.Flags.Default)
        )
        self.addChild(Gaffer.StringPlug("clearRender", defaultValue="clearRender", flags=Gaffer.Plug.Flags.Default))

        self.addChild(
            Gaffer.IntPlug("startFrame", Gaffer.Plug.Direction.In, defaultValue=0, flags=Gaffer.Plug.Flags.Default)
        )

        self.addChild(
            Gaffer.IntPlug("endFrame", Gaffer.Plug.Direction.In, defaultValue=100, flags=Gaffer.Plug.Flags.Default)
        )

        self.addChild(
            Gaffer.StringPlug("fileName", Gaffer.Plug.Direction.In, defaultValue="", flags=Gaffer.Plug.Flags.Default)
        )

    def submit_local_render(self):
        import GafferUI

        dispatcher = GafferDispatch.LocalDispatcher()

        dispatcher["framesMode"].setValue(2)  # custom range
        start_frame = self["startFrame"].getValue()
        end_frame = self["endFrame"].getValue()
        frange = f"{start_frame}-{end_frame}"
        dispatcher["frameRange"].setValue(frange)

        dialog = GafferUI.ConfirmationDialogue(
            title="Dispatch",
            message="Do you want to dispatch the job locally ?\n "
            "It freezes Gaffer and this can take up some time.\n "
            "You can check if the job status in the `Local Jobs` panel",
        )
        open_in_player = GafferUI.BoolWidget(
            "Open in external player when done",
            checked=Render2D._open_in_player
        )
        dialog._getWidget().append(open_in_player)

        confirm = dialog.waitForConfirmation()
        if not confirm:
            return

        # Remember the choice for the next local render this session
        Render2D._open_in_player = open_in_player.getState()

        dispatcher.dispatch([self["ImageWriter"]])

        if Render2D._open_in_player:
            self.open_in_external_player()

        GafferUI.ConfirmationDialogue(title="Job done", message="Job done").waitForConfirmation()

    def open_in_external_player(self):
        """Open the rendered frames in the external player set in the
        Gaffer preferences."""
        import GafferUI
        import ayon_gaffer.api.lib
        import ayon_gaffer.api.pipeline

        with GafferUI.ErrorDialogue.ErrorHandler(
            title="Open in External Player"
        ):
            script = self.scriptNode()
            path = ayon_gaffer.api.pipeline.expand_sequence_path(
                script, self["fileName"].getValue())
            if not path:
                raise RuntimeError(f"No file name set on {self.getName()}.")

            ayon_gaffer.api.lib.launch_external_player(
                path,
                self["startFrame"].getValue(),
                self["endFrame"].getValue(),
                ayon_gaffer.api.pipeline.get_script_fps(script),
                script=script
            )

    def read_from_render(self):
        read_node = GafferImage.ImageReader("ReadFromRender")
        self.parent().addChild(read_node)
        read_node["fileName"].setInput(self["fileName"])


    def clear_renders(self):
        import GafferUI
        result = GafferUI.ConfirmationDialogue(
            title="Are you sure?",
            message="This will delete your rendered frames"
            ).waitForConfirmation()
        if not result:
            return
        dirpath = os.path.dirname(self["fileName"].getValue())
        for f in os.listdir(dirpath):
            path = os.path.join(dirpath, f)
            log.info("Removing: `{}`".format(path))
            try:
                os.remove(path)
            except OSError as err:
                log.info(f"Unable to remove {path}: {err}")


plugs = {
    "localRender": [
        "nodule:type",
        "",
        "layout:section",
        "Settings",
        "plugValueWidget:type",
        "GafferUI.ButtonPlugValueWidget",
        "buttonPlugValueWidget:clicked",
        "plug.node().submit_local_render()",
        "label",
        "Render Local",
        "description",
        "Render Local (no publish)",
    ],
    "readFromRender": [
        "nodule:type",
        "",
        "layout:section",
        "Settings",
        "plugValueWidget:type",
        "GafferUI.ButtonPlugValueWidget",
        "buttonPlugValueWidget:clicked",
        "plug.node().read_from_render()",
        "label",
        "Read From Rendered",
        "description",
        "Create a Read node with the rendered images",
    ],
    "clearRender": [
        "nodule:type",
        "",
        "layout:section",
        "Settings",
        "plugValueWidget:type",
        "GafferUI.ButtonPlugValueWidget",
        "buttonPlugValueWidget:clicked",
        "plug.node().clear_renders()",
        "label",
        "Clear Renders",
        "description",
        "Delete all the rendered images on disk",
    ],
    "startFrame": [
        "nodule:type",
        "",
        "description",
        "The start frame for the render.",
        "layout:section",
        "Settings",
    ],
    "endFrame": [
        "nodule:type",
        "",
        "description",
        "The end frame for the render.",
        "layout:section",
        "Settings",
    ],
    "fileName": [
        "nodule:type",
        "",
        "description",
        "The output file name for the render.",
        "layout:section",
        "Settings",
    ],
}

for i, (_, v) in enumerate(plugs.items()):
    v.append("layout:index")
    v.append(i)

Gaffer.Metadata.registerNode(
    Render2D,
    "description",
    "Renders 2D images",
    "nodeGadget:color",
    imath.Color3f(0.3203125, 0.125, 0.0),
    "noduleLayout:customGadget:addButtonTop:visible",
    False,
    "noduleLayout:customGadget:addButtonBottom:visible",
    False,
    "noduleLayout:customGadget:addButtonLeft:visible",
    False,
    "noduleLayout:customGadget:addButtonRight:visible",
    False,
    plugs=plugs,
)
