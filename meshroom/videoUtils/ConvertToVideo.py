__version__ = "1.0"

from meshroom.core import desc
from meshroom.core.desc.validators import success, error


class ConvertToVideo(desc.CommandLineNode):
    """This node converts an input sequence of images or a video into a video that may or may not be compressed with the specified characteristics using FFMPEG."""

    category = "Video"

    inputs = [
        desc.File(
            name="inputFiles",
            description="Input images or video to convert into a compressed video, with or without a pattern.",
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
        desc.GroupAttribute(
            name="compressionOptions",
            description="Compression settings.",
            items=[
                desc.ChoiceParam(
                    name="compressionType",
                    description="Type of the compression to apply. Compressing will reduce the size of the output video but might \n"
                                "degrade its quality.\n"
                                " - none: No compression will be applied\n"
                                " - fast: FFMPEG's 'fast' preset will be applied\n"
                                " - veryfast: FFMPEG's 'veryfast' preset will be applied",
                    values=["none", "fast", "veryfast"],
                    value="veryfast",
                    validators=[
                        lambda node, _: success() if not (node.compressionOptions.compressionType.value != "none" and node.inputExtension.value == "exr") else error("FFMPEG presets cannot be applied for .exr inputs. The compression type should be set to \"none\" for .exr inputs.")
                    ],
                    exclusive=True,
                ),
                desc.ChoiceParam(
                    name="resolutionFps",
                    label="Resolution And Framerate",
                    description="Resolution and framerate to use when generating the video, with the format 'HEIGHTpFPS'.",
                    values=["1080p30", "720p30", "576p25", "480p30"],
                    value="1080p30",
                    exclusive=True,
                ),
            ]
        ),
        desc.StringParam(
            name="outputName",
            description="Filename of the output video.",
            value="output.mp4",
            invalidate=False,
        ),
        desc.FloatParam(
            name="pixelRatio",
            label="Pixel Aspect Ratio",
            description="Pixel aspect ratio to take into account when generating the output video.\n"
                        "The set aspect ratio will be applied on the width of the output video.\n"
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
                    description="Custom size for the output video.",
                    items=[
                        desc.BoolParam(
                            name="overrideRes",
                            label="Override Size",
                            description="Override the preset size with a custom one.",
                            value=False,
                        ),
                        desc.StringParam(
                            name="outputSize",
                            description="Size of the output video, written as \"width:height\" (e.g. 320:200). Setting either width or height to -1 will preserve the aspect ratio.\n"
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
                            description="Framerate for the output video.",
                            value=24,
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
            name="outputVideo",
            description="Generated video.",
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

        # Depending on the compression type, use the corresponding FFMPEG profiles
        compression = " "
        compressionType = chunk.node.attribute("compressionOptions.compressionType").value
        if compressionType == "fast":
            compression = " -profile:v main -preset fast -movflags +faststart "
        elif compressionType == "veryfast":
            compression = " -profile:v main -preset veryfast -movflags +faststart "

        # Initialize the resolution and framerate for the output
        size = ""
        fps = "30"
        width = "-1"
        height = "-1"
        resolution = chunk.node.attribute("compressionOptions.resolutionFps").value

        # Set the resolution and framerate based on the predetermined settings
        if resolution == "1080p30":
            height = "1080"
        elif resolution == "720p30":
            height = "720"
        elif resolution == "576p25":
            height = "576"
            fps = "25"
        else:
            height = "480"

        # If the options to override the size and/or framerate are enabled, use those custom values over the
        # predetermined ones. Each override only replaces its own value: overriding the framerate alone must keep
        # the preset size, otherwise the video is generated at the full input resolution
        if chunk.node.attribute("customResFps.customSize.outputSize").enabled:
            width, height = chunk.node.attribute("customResFps.customSize.outputSize").value.split(":")
        if chunk.node.attribute("customResFps.customFramerate.framerate").enabled:
            fps = chunk.node.attribute("customResFps.customFramerate.framerate").value

        # Set the pixel ratio if needed: the width is stretched by the ratio while the height is computed from the
        # unstretched width (an automatic height would otherwise follow the stretched width and cancel the ratio).
        # Stretched widths are rounded down to even values for libx264.
        pixelRatio = chunk.node.attribute("pixelRatio").value
        if pixelRatio != 1.0:
            if width == "-1":
                if height == "-1":
                    baseWidth = "iw"
                    height = "trunc(ih/2)*2"
                else:
                    baseWidth = height + "*iw/ih"
                width = "trunc(" + baseWidth + "*" + str(pixelRatio) + "/2)*2"
            else:
                if height == "-1":
                    height = "trunc(" + width + "*ih/iw/2)*2"
                width = str(int(int(width) * pixelRatio / 2) * 2)

        # libx264 requires even dimensions: "-2" keeps the aspect ratio like "-1" but rounds to an even value.
        # If no rescale is requested at all ("-1:-1"), still round the input size down to even values.
        if width == "-1" and height == "-1":
            width, height = "trunc(iw/2)*2", "trunc(ih/2)*2"
        else:
            width = "-2" if width == "-1" else width
            height = "-2" if height == "-1" else height

        # Set the final size with the computed width and height
        size = width + ":" + height

        # The scale filter adjusts the sample aspect ratio to preserve the input's display aspect ratio, which
        # would make players squeeze the stretched width back: force square pixels when a pixel ratio is applied
        if pixelRatio != 1.0:
            size += ",setsar=1"

        # For image sequences, "-framerate" is an input option and must precede "-i".
        # Video demuxers do not accept it, so use the output option "-r" instead.
        inputFps = " "
        outputFps = " "
        if chunk.node.attribute("isVideo").value:
            outputFps = " -r " + str(fps) + " "
        else:
            inputFps = " -framerate " + str(fps) + " "

        # Quote the input so the shell does not expand the glob pattern itself (ffmpeg would then take
        # every file after the first one as an output and overwrite it), and quote the filter since
        # it may contain shell-special characters.
        self.commandLine = "ffmpeg -y" + isExr + patternType + inputFps + "-i \"" + inputValue + "\"" + \
                           compression + " -c:v libx264 -level 42" + outputFps + "-vf \"scale=" + size + "\"" + \
                           " {outputVideoValue}"

        desc.CommandLineNode.processChunk(self, chunk)

