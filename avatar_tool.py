"""Run the SDK's avatar utilities without toggling DTR/RTS on the S3."""
import collections
from pathlib import Path
import sys
import subprocess
import tempfile

from muse_usb import connect, port_name

sys.path.insert(0, str(Path(__file__).resolve().parent / "sdk/esp32/tools/muse"))
import chat


class LocalBoard(chat.Board):
    def __init__(self, port):
        if port != port_name():
            raise chat.BoardError("Unexpected board")
        self.port = port
        self.ser = connect(port)
        self.ser.timeout = 0.05
        self.paced = False
        self.buf = b""
        self.log = collections.deque(maxlen=30)
        self.last_seq = None
        self.lost_lines = 0
        self.write(b"w\n")
        self.drain(0.25)


if __name__ == "__main__":
    chat.Board = LocalBoard
    choice = sys.argv.pop(1)
    if choice == "pixel":
        import pixel_avatar as tool
    elif choice == "clips":
        import avatar_clips as tool
        if sys.argv[1:3] == ["convert", "--soft-black"]:
            del sys.argv[2]
            sdk_encode = tool.convert_clip

            def encode_with_matte(path, ffmpeg, edge, fps, crf):
                # The SDK checks the original against its manifest before this call.
                with tempfile.TemporaryDirectory(dir=path.parent) as work:
                    intermediate = Path(work) / "matte.mkv"
                    subprocess.run(["pwsh.exe", "-NoProfile", "-File",
                                    Path(__file__).with_name("Convert-AvatarEdges.ps1"),
                                    "-Source", path, "-Destination", intermediate,
                                    "-Fps", str(fps)], check=True, timeout=120)
                    return sdk_encode(intermediate, ffmpeg, edge, fps, crf)

            tool.convert_clip = encode_with_matte
    else:
        raise SystemExit("Select pixel or clips")
    tool.main()
