__version__ = "1.0"

import os
from meshroom.core import desc


class ConvertSeqToVideo(desc.CommandLineNode):
    """Create a video from images."""

    # Use scale to avoid not even width or height ffmpeg error
    commandLine = 'ffmpeg -y -framerate {framerateValue} -pattern_type glob -i {imagesValue}  -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" {outputVideoValue} '

    category = "Video"

    inputs = [
        desc.File(
            name="images",
            description="List of the images.",
            value="",
        ),
        desc.FloatParam(
            name="framerate",
            description="Video framerate.",
            value=24.0,
            range=(10.0, 120.0, 1.0),
        ),
    ]

    outputs = [
        desc.File(
            name="outputVideo",
            description="Output video file.",
            value="{nodeCacheFolder}/video.mp4",
        ),
    ]
