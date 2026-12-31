# mrVideoUtils
Custom Python nodes dedicated to video creation and manipulation for Meshroom.

## Installation

Install the plugin with Meshroom's **Plugin Manager**: it downloads the plugin and installs its dependencies, including
FFmpeg.

**GenerateVideoFromSfM** also needs the AliceVision Python bindings (`pyalicevision`), which are included in the Meshroom
releases.

### Manual installation

Clone this repository and, from its root, install the dependencies in a `venv` folder with
[uv](https://docs.astral.sh/uv/):

```
UV_PROJECT_ENVIRONMENT=venv uv sync --no-install-project
```

Then add the plugin to Meshroom's plugin paths before starting it:

```
export MESHROOM_PLUGINS_PATH=/path/to/mrVideoUtils:$MESHROOM_PLUGINS_PATH
```

Without the `venv` folder, the nodes use the `ffmpeg` executable from the `PATH`. FFmpeg 9 does not work
for `.exr` images: it removed an option the nodes need to get correct colors.

## Nodes

All the nodes are in the **Video** category.

### ConvertToVideo

Converts a sequence of images, or an existing video, to an H.264 video.

- **Input Files**: a folder of images, or a video if **Video Input** is enabled.
- **Input Extension**: the extension of the images to use in the folder (`jpg`, `jpeg`, `png` or `exr`). Leave it empty to
  set a pattern in **Input Files** instead, e.g. `/path/to/images/img_*.jpg`.
- **Compression Type**: `none`, `fast` or `veryfast`. It must be `none` for `.exr` images.
- **Resolution And Framerate**: the height and framerate of the video, from `480p30` to `1080p30`. The width follows the
  aspect ratio of the input.
- **Output Name**: the filename of the video, `output.mp4` by default.

The advanced parameters set a custom size or framerate, and a pixel aspect ratio for anamorphic images.

### ConvertToGif

Converts a sequence of images, or an existing video, to a GIF. It has the same parameters as **ConvertToVideo**, without
the compression, and its resolutions go from `360p10` to `720p15`.

### ConvertVideoToSeq

Extracts all the frames of a video as images.

- **Video File**: the video to extract the frames from.
- **Output Sequence Pattern**: the filenames of the images, `frame_%04d.png` by default. The extension sets their format.

### GenerateVideoFromSfM

Generates an H.264 video from the images of an SfMData file, ordered by frame ID and at their original resolution. The
images must all have the same extension.

- **Input**: the SfMData file.
- **Camera Frame Rate**: the framerate of the video, 24 by default.
