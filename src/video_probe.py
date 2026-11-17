"""Restricted child-process entry point for native media inspection."""
import json
import sys

import av


def main():
    if sys.platform == "linux":
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
        resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
    av.logging.set_level(av.logging.PANIC)
    from src.media import inspect_video
    try:
        with open(sys.argv[1], "rb") as stream:
            result = inspect_video(stream, int(sys.argv[2]))
    except (ValueError, av.FFmpegError):
        result = {"error": "Upload a supported, valid video within duration, frame-rate and resolution limits"}
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
