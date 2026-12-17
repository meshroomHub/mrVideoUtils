__version__ = "2.0"

from meshroom.core import desc


class ConvertToGif(desc.CommandLineNode):
    """This node converts an input sequence of images or a video into a GIF with the specified characteristics using FFMPEG."""

    category = "Video"

    inputs = [
        desc.File(
            name="inputFiles",
            description="Input images or video to convert into a GIF, with or without a pattern.",
            value="",
        ),
        desc.BoolParam(
            name="isVideo",
            label="Video Input",
            description="True if the input is a video file, false otherwise. This will disable the \"Input Extension\" parameter.",
            value=False,
        ),
        desc.ChoiceParam(
            name="inputExtension",
            description="Extension of the input images. This will be used to determine which images are to be used if \n"
                        "a directory is provided as the input. If \"\" is selected, the provided input will be used as such.",
            values=["", "jpg", "jpeg", "png", "exr"],
            value="jpg",
            exclusive=True,
            enabled=lambda node: not node.isVideo.value,
        ),
        desc.ChoiceParam(
            name="resolutionFps",
            label="Resolution And Framerate",
            description="Resolution and framerate to use when generating the GIF, with the format 'HEIGHTpFPS'.",
            values=["720p15", "480p15", "360p10"],
            value="480p15",
            exclusive=True,
        ),
        desc.StringParam(
            name="outputName",
            description="Filename of the output GIF.",
            value="output.gif",
            invalidate=False,
        ),
        desc.FloatParam(
            name="pixelRatio",
            label="Pixel Aspect Ratio",
            description="Pixel aspect ratio to take into account when generating the output GIF.\n"
                        "The set aspect ratio will be applied on the width of the output GIF.\n"
                        "The pixel aspect ratio will still be enforced even if a custom size has been provided.",
            value=1.0,
            range=(1.0, 10.0, 0.1),
            advanced=True,
        ),
        desc.GroupAttribute(
            name="customResFps",
            label="Custom Resolution And Framerate",
            description="Override the resolution and framerate settings.",
            advanced=True,
            items=[
                desc.GroupAttribute(
                    name="customSize",
                    label="Size",
                    description="Custom size for the output GIF.",
                    items=[
                        desc.BoolParam(
                            name="overrideRes",
                            label="Override Size",
                            description="Override the preset size with a custom one.",
                            value=False,
                        ),
                        desc.StringParam(
                            name="outputSize",
                            description="Size of the output GIF, written as \"width:height\" (e.g. 320:200). Setting either width or height to -1 will preserve the aspect ratio.\n"
                                        "Setting the size to \"-1:-1\" means no rescale will be applied.",
                            value="-1:-1",
                            advanced=True,
                            enabled=lambda node: node.customResFps.customSize.overrideRes.value
                        )
                    ]
                ),
                desc.GroupAttribute(
                    name="customFramerate",
                    label="Framerate",
                    description="Framerate.",
                    items=[
                        desc.BoolParam(
                            name="overrideFps",
                            label="Override Framerate",
                            description="Override the preset framerate with a custom one.",
                            value=False,
                        ),
                        desc.IntParam(
                            name="framerate",
                            description="Framerate for the output GIF.",
                            value=10,
                            range=(1, 100, 1),
                            advanced=True,
                            enabled=lambda node: node.customResFps.customFramerate.overrideFps.value
                        )
                    ]
                )
            ]
        )
    ]

    outputs = [
        desc.File(
            name="outputGif",
            label="Output GIF",
            description="Generated GIF.",
            value="{nodeCacheFolder}/{outputNameValue}",
        )
    ]

    def processChunk(self, chunk):
        # Input files: if not a video or a regular expression, create a regular expression using the set file extension
        inputValue = "{inputFilesValue}"
        if chunk.node.attribute("inputExtension").enabled and chunk.node.attribute("inputExtension").value != "":
            inputValue = "{inputFilesValue}/*.{inputExtensionValue}"

        # If the input is not a video, use the pattern_type option
        patternType = " "
        if not chunk.node.attribute("isVideo").value:
            patternType = " -pattern_type glob "

        # If the input files are .exr files, a specific option must be applied to get correct colors
        isExr = " "
        if chunk.node.attribute("inputExtension").enabled and chunk.node.attribute("inputExtension").value == "exr":
            isExr = " -apply_trc iec61966_2_1 "

        # Initialize the resolution and framerate for the output
        fps = "15"
        width = "-1"
        height = "-1"
        resolution = chunk.node.attribute("resolutionFps").value

        # Set the resolution and framerate based on the predetermined settings
        if resolution == "720p15":
            height = "720"
        elif resolution == "480p15":
            height = "480"
        else:
            height = "360"
            fps = "10"

        # If the options to override the size and/or framerate are enabled, use those custom values over the
        # predetermined ones. Each override only replaces its own value: overriding the framerate alone must keep
        # the preset size, otherwise the GIF is generated at the full input resolution
        if chunk.node.attribute("customResFps.customSize.outputSize").enabled:
            width, height = chunk.node.attribute("customResFps.customSize.outputSize").value.split(":")
        if chunk.node.attribute("customResFps.customFramerate.framerate").enabled:
            fps = chunk.node.attribute("customResFps.customFramerate.framerate").value

        # Set the pixel ratio if needed: the width is stretched by the ratio while the height is computed from the
        # unstretched width (an automatic height would otherwise follow the stretched width and cancel the ratio)
        pixelRatio = chunk.node.attribute("pixelRatio").value
        if pixelRatio != 1.0:
            if width == "-1":
                if height == "-1":
                    baseWidth = "iw"
                    height = "ih"
                else:
                    baseWidth = height + "*iw/ih"
                width = "trunc(" + baseWidth + "*" + str(pixelRatio) + ")"
            else:
                if height == "-1":
                    height = "trunc(" + width + "*ih/iw)"
                width = str(int(int(width) * pixelRatio))

        filters = "scale=" + width + ":" + height + ":flags=lanczos"

        # The scale filter adjusts the sample aspect ratio to preserve the input's display aspect ratio, which
        # would make viewers squeeze the stretched width back: force square pixels when a pixel ratio is applied
        if pixelRatio != 1.0:
            filters += ",setsar=1"

        # Generate a 256-color palette from the frames and use it to encode the GIF: FFMPEG's default fixed
        # palette gives a much lower quality without producing smaller files
        filters += ",split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"

        # For image sequences, "-framerate" is an input option and must precede "-i" (the fps filter would drop
        # frames from the default 25 fps input instead). Video demuxers do not accept it, so use the fps filter.
        inputFps = " "
        if chunk.node.attribute("isVideo").value:
            filters = "fps=" + str(fps) + "," + filters
        else:
            inputFps = " -framerate " + str(fps) + " "

        # Quote the input so the shell does not expand the glob pattern itself (ffmpeg would then take
        # every file after the first one as an output and overwrite it), and quote the filters since
        # they may contain shell-special characters.
        self.commandLine = "ffmpeg -y" + isExr + patternType + inputFps + "-i \"" + inputValue + "\"" + \
                           " -filter_complex \"" + filters + "\" {outputGifValue}"

        desc.CommandLineNode.processChunk(self, chunk)
