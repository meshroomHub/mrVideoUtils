import glob
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parents[2]


def _escapeBraces(path):
    """Escape the braces of a path to use it in a command line, which Meshroom formats with str.format()."""
    return Path(path).as_posix().replace("{", "{{").replace("}", "}}")


def ffmpegExecutable():
    """
    Return the quoted FFMPEG executable to use in a command line: the one installed by imageio-ffmpeg in the
    plugin's virtual environment if there is one, otherwise the one from the PATH.

    The nodes run in Meshroom's Python, which cannot import imageio-ffmpeg from the plugin's virtual environment.
    Its executable is not named "ffmpeg" (e.g. "ffmpeg-win-x86_64-v7.1.exe"), so it is not found through the PATH.
    """
    for sitePackages in ("Lib/site-packages", "lib*/python*/site-packages"):
        for executable in (_PLUGIN_ROOT / "venv").glob(sitePackages + "/imageio_ffmpeg/binaries/ffmpeg-*"):
            return f'"{_escapeBraces(executable)}"'
    return "ffmpeg"


def concatInput(images, framerate, listFile):
    """
    Write the list of images to "listFile", and return the FFMPEG input options to read them in that order.
    """
    # In an FFMPEG list, a quote within a quoted path is written '\''
    paths = [Path(image).as_posix().replace("'", "'\\''") for image in images]
    lines = ["ffconcat version 1.0"] + [f"file '{path}'" for path in paths]
    Path(listFile).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f'-r {framerate} -f concat -safe 0 -i "{_escapeBraces(listFile)}"'


def globInput(chunk, pattern, framerate):
    """
    Return the FFMPEG input options to read the images matching a glob pattern.

    Args:
        chunk: the chunk being processed.
        pattern: the glob pattern, which can contain Meshroom's command line variables.
        framerate: the framerate of the image sequence.
    """
    if sys.platform != "win32":
        return f'-pattern_type glob -framerate {framerate} -i "{pattern}"'

    # FFMPEG does not support glob patterns on Windows: list the images here instead
    pattern = pattern.format(inputFilesValue=chunk.node.attribute("inputFiles").getValueStr(withQuotes=False),
                             inputExtensionValue=chunk.node.attribute("inputExtension").value)
    images = sorted(glob.glob(pattern))
    if not images:
        raise RuntimeError(f"No image found for '{pattern}'")
    return concatInput(images, framerate, Path(chunk.node.internalFolder) / "images.ffconcat")
