__version__ = "1.0"

import os
import logging
from pathlib import Path
from meshroom.core import desc

from .ffmpegUtils import ffmpegExecutable


class ConvertVideoToSeq(desc.CommandLineNode):
    """Extract frames from a video."""

    category = "Video"

    inputs = [
        desc.File(
            name="videoFile",
            description="Video file to extract the frames from.",
            value="",
        ),
        desc.StringParam(
            name="pattern",
            label="Output Sequence Pattern",
            description="Filename pattern for the output frames.",
            value="frame_%04d.png",
        ),
    ]

    outputs=[
        desc.File(
            name="outputFolder",
            description="Folder where to save the frames.",
            value="{nodeCacheFolder}/frames",
        ),
        desc.File(
            name="outputSequence",
            description="Output image sequence.",
            value="{nodeCacheFolder}/frames/*",
            semantic="sequence",
            commandLineGroup="",
        ),
    ]

    def processChunk(self, chunk):
        folder = chunk.node.outputFolder.value
        logging.warning('Convert video to seq folder: {}'.format(folder))
        if not os.path.exists(folder):
            os.makedirs(folder)
        self.commandLine = ffmpegExecutable() + ' -y -i "{videoFileValue}" "{outputFolderValue}/{patternValue}"'
        desc.CommandLineNode.processChunk(self, chunk)
