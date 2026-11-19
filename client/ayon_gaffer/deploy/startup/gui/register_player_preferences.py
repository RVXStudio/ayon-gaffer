"""Register external player preferences.

Adds an "External Player" section to Gaffer's preferences
(Edit > Preferences...) where the user can set the path to an external
image sequence player and the arguments used to invoke it.

The values are stored on the application's preferences node:

    preferences = application.root()["preferences"]["externalPlayer"]
    preferences["executable"].getValue()
    preferences["arguments"].getValue()

The arguments are a python format string, see `ARGUMENT_TOKENS`.
Use `ayon_gaffer.api.lib.launch_external_player()` to launch the player.
"""
import Gaffer

# Make sure linter ignores undefined `application`, Gaffer startup provides it
application = application  # noqa

PLUG_NAME = "externalPlayer"

ARGUMENT_TOKENS = {
    "path": "Path to the frames, e.g. `/renders/beauty.####.exr`.",
    "path_printf": "Path to the frames with printf style padding, e.g. "
                   "`/renders/beauty.%04d.exr`.",
    "start": "First frame of the sequence.",
    "end": "Last frame of the sequence.",
    "fps": "Framerate.",
}

preferences = application.root()["preferences"]

if PLUG_NAME not in preferences:
    player_plug = Gaffer.Plug()
    player_plug["executable"] = Gaffer.StringPlug(
        defaultValue="/opt/openrv32/bin/rv"
    )
    player_plug["arguments"] = Gaffer.StringPlug(
        defaultValue="{path_printf} -in {start} -out {end} -fps {fps}"
    )
    preferences[PLUG_NAME] = player_plug

_tokens_description = "\n".join(
    f"- `{{{token}}}` : {description}"
    for token, description in ARGUMENT_TOKENS.items()
)

Gaffer.Metadata.registerNode(

    Gaffer.Preferences,

    plugs={

        PLUG_NAME: {
            "description": "Settings for the external player used to "
                           "view image sequences.",
            "layout:section": "External Player",
            "plugValueWidget:type": "GafferUI.LayoutPlugValueWidget",
        },

        f"{PLUG_NAME}.executable": {
            "description": "Path to the external player executable.",
            "label": "Player Path",
            "plugValueWidget:type": "GafferUI.FileSystemPathPlugValueWidget",
            "path:leaf": True,
            "path:valid": True,
        },

        f"{PLUG_NAME}.arguments": {
            "description": (
                "Arguments passed to the external player. The following "
                "tokens are replaced when the player is launched :\n\n"
                + _tokens_description
            ),
            "label": "Arguments",
        },

    }

)
