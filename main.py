"""Entry program for the make.fun bounty "Astral Age Sprint: One Minute of
Star Magic".

Running it copies the sheet of 8 stills (keyframes.jpg) -- made from the
entry's own video, video.mp4, at one sixteenth, three sixteenths, and so on
into the video -- to $MAKEFUN_OUTPUT_DIR/entry.png (default
/output/entry.png) and prints the path.

Python 3.13, standard library only. The video itself was made before entry
by generate_video.py (in this repository), run on my own machine: 45 s of
procedural 80s New Age space-magic fantasy -- nebula skies, chrome
geometry, glowing sigils, a hooded traveller -- with original synthesised
pad audio. No borrowed footage, art, music, logos or characters.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> None:
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    # Clear only the entries INSIDE the output dir, never the dir itself:
    # the grader's /output is a mount point that cannot be removed.
    for name in os.listdir(out_dir):
        path = os.path.join(out_dir, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
    src = os.path.join(HERE, "keyframes.jpg")
    dst = os.path.join(out_dir, "entry.png")
    # The gate caps the sheet at 1024x1024 and 1 MiB; refuse to hand in a
    # sheet that breaks them instead of failing silently on the server.
    # JPEG dimensions are read from the file header with the standard
    # library alone (no Pillow in the sandbox).
    width, height = _jpeg_size(src)
    size = os.path.getsize(src)
    if width > 1024 or height > 1024 or size > 1048576:
        raise SystemExit(
            f"keyframes.jpg breaks the gate: {width}x{height}, {size} bytes")
    shutil.copyfile(src, dst)
    print(dst)


def _jpeg_size(path):
    """Width and height of a JPEG file, from its SOF marker."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"\xff\xd8":
        raise SystemExit("keyframes.jpg is not a JPEG file")
    i = 2
    while i < len(data) - 1:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):  # SOF0/1/2: precision, H, W
            height = int.from_bytes(data[i + 5:i + 7], "big")
            width = int.from_bytes(data[i + 7:i + 9], "big")
            return width, height
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = int.from_bytes(data[i + 2:i + 4], "big")
        i += 2 + length
    raise SystemExit("no SOF marker found in keyframes.jpg")


if __name__ == "__main__":
    main()
