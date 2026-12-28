"""Build a synthetic, offline preview with GCC and optionally encode it with FFmpeg."""
from pathlib import Path
import argparse
import subprocess
import tempfile
import sys

HERE = Path(__file__).resolve().parent
MUSE = HERE.parents[1] / 'sdk/esp32/components/muse'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('board', choices=['round', 'rectangle'])
    p.add_argument('--output', type=Path, help='optional silent preview MP4')
    p.add_argument('--source', type=Path, default=MUSE, help='directory containing muse_glass.c and .h')
    p.add_argument('--legacy', action='store_true', help='approximate 1.2.0 cadence when comparing archived sources')
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / ('preview.exe' if sys.platform == 'win32' else 'preview')
        subprocess.run(['gcc', '-O3', '-std=c11', '-Wall', '-Wextra', '-Werror',
                        '-I', args.source, args.source / 'muse_glass.c', HERE / 'preview.c',
                        '-lm', '-o', binary], check=True)
        cmd = [binary, args.board, 'raw' if args.output else 'bench', 'legacy' if args.legacy else 'current']
        if not args.output:
            subprocess.run(cmd, check=True)
            return
        size = '466x466' if args.board == 'round' else '368x448'
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as render:
            try:
                subprocess.run(['ffmpeg', '-loglevel', 'error', '-n', '-f', 'rawvideo',
                                '-pixel_format', 'rgb565le', '-video_size', size, '-framerate', '30',
                                '-i', '-', '-an', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p',
                                '-movflags', '+faststart', args.output], stdin=render.stdout, check=True)
            finally:
                render.stdout.close()
            if render.wait():
                raise SystemExit('Renderer failed')


if __name__ == '__main__':
    main()
