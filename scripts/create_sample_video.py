"""Create a small synthetic video for local upload checks without personal media."""
import argparse
from pathlib import Path

import av
import numpy as np


def make_sample_video(path, seconds=3):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    generator = np.random.default_rng(42)
    with av.open(str(path), mode="w", format="mp4") as container:
        stream = container.add_stream("mpeg4", rate=12)
        stream.width, stream.height = 128, 224
        stream.pix_fmt = "yuv420p"
        stream.bit_rate = 1000000
        for frame_number in range(int(seconds * 12)):
            pixels = generator.integers(0, 256, size=(224, 128, 3), dtype=np.uint8)
            pixels[:, :16] = [min(255, frame_number * 5), 90, 130]
            for packet in stream.encode(av.VideoFrame.from_ndarray(pixels, format="rgb24")):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="outputs/demo-video.mp4")
    arguments = parser.parse_args()
    print(make_sample_video(arguments.output).resolve())
