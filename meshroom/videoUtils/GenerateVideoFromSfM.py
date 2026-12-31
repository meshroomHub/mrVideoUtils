__version__ = "1.0"

from meshroom.core import desc

from meshroom.core.utils import VERBOSE_LEVEL

from .ffmpegUtils import concatInput, ffmpegExecutable

class GenerateVideoFromSfM(desc.CommandLineNode):
    """Generate a video from an SfMData ordered by frameId."""

    category = "Video"

    inputs = [
        desc.File(
            name="input",
            description="SfMData used to get the list of images.",
            value="",
        ),
        desc.FloatParam(
            name="framerate",
            label="Camera Frame Rate",
            description="Define the camera's Frames per second.",
            value=24.0,
            range=(1.0, 60.0, 1.0),
        ),
        desc.ChoiceParam(
            name="verboseLevel",
            description="Verbosity level (fatal, error, warning, info, debug, trace).",
            values=VERBOSE_LEVEL,
            value="info",
        )
    ]

    outputs = [
        desc.File(
            name="directory",
            label="Intermediate Directory",
            description="Intermediate directory.",
            value="{nodeCacheFolder}",
        ),
        desc.File(
            name="outputVideo",
            description="Generated video.",
            value="{nodeCacheFolder}/output.mp4",
        )
    ]

    def processChunk(self, chunk):
        from pathlib import Path
        import shutil
        import sys

        import logging
        logging.getLogger().setLevel(chunk.node.verboseLevel.value.upper())

        from pyalicevision import sfmDataIO as avsfmdataio
        from pyalicevision import sfmData as avsfmdata

        logging.info("Open input file")
        data = avsfmdata.SfMData()
        ret = avsfmdataio.load(data, chunk.node.input.value, avsfmdataio.VIEWS)
        if not ret:
            logging.error(f"Cannot open input {chunk.node.input.value}")
            raise RuntimeError()

        # Store all image path in sfmData indexed by frame id
        views = data.getViews()
        viewsPerFrameId = {}
        for viewId in views:
            view = views[viewId]
            frameId = view.getFrameId()
            viewsPerFrameId[frameId] = view.getImage().getImagePath()

        if len(viewsPerFrameId) == 0:
            logging.error("No valid views in SfmData")
            raise RuntimeError()

        # Sort path per frameId
        viewsPerFrameId = dict(sorted(viewsPerFrameId.items()))
        # Check intermediate directory
        intermediate_directory = Path(chunk.node.directory.value) / "links"
        if intermediate_directory.exists():
            shutil.rmtree(intermediate_directory)
        intermediate_directory.mkdir(parents=True, exist_ok=True)

        pos = 0
        suffix = ""
        for frameId, path in viewsPerFrameId.items():
            target = Path(path)
            if suffix == "":
                suffix = target.suffix
            if target.suffix.lower() != suffix.lower():
                logging.error("Multiple image types found.")
                raise RuntimeError()

            # Creating symbolic links requires specific privileges on Windows: use a list of images instead
            if sys.platform == "win32":
                continue

            # Create a link using a sequential order
            link = intermediate_directory / f"{pos:012d}{suffix}"

            # Force symlink creation
            if link.exists() or link.is_symlink():
                link.unlink()

            # Create symbolic link
            link.symlink_to(target)
            pos = pos + 1

        framerate = chunk.node.framerate.value
        if sys.platform == "win32":
            inputOptions = concatInput(viewsPerFrameId.values(), framerate, intermediate_directory / "images.ffconcat")
        else:
            inputOptions = f'-framerate {framerate} -start_number 0 -i "{intermediate_directory}/%012d{suffix}"'

        self.commandLine = f'{ffmpegExecutable()} -y {inputOptions} -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" ' \
                           f'-c:v libx264 -pix_fmt yuv420p "{chunk.node.outputVideo.value}"'
        desc.CommandLineNode.processChunk(self, chunk)
