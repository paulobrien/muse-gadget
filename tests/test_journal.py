"""Exercise the ESP32 recorder, outbox and wire format without a microphone or network."""
import base64
import asyncio
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest
import wave
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "sdk/esp32/components"
M = COMP / "muse"


def extract(file, start, end=None):
    source = (M / file).read_text()
    first = source.index(start)
    return source[first:source.index(end, first) if end else None]


def harness():
    # Exercise the actual page scanner and transition logic. Replace hardware
    # AEAD with a marker only for injecting read failures into the mock flash.
    store = extract("muse_journal_store.c", "#define MAGIC", "static bool crypt_page")
    store += """
static bool crypt_page(store_t *s, journal_store_t *j, unsigned i, unsigned n, bool write)
{
    sector_t *p=(sector_t *)s->page;
    if (write) {
        p->magic=MAGIC; p->name=s->meta.name; p->index=i; p->count=n;
        memcpy(p->encrypted,j->packets,sizeof(j->packets));
        p->encrypted[sizeof(j->packets)]=p->encrypted[0];
        return true;
    }
    memcpy(j->packets,p->encrypted,sizeof(j->packets));
    return p->index==i && p->magic==MAGIC && p->name==s->meta.name &&
           p->encrypted[sizeof(j->packets)]==p->encrypted[0];
}
"""
    store += extract("muse_journal_store.c", "static bool blank", "/* Flash operations")
    recorder = extract("muse_chat_text.c", "size_t muse_hatch_base64(", "/* Last CAPTION")
    recorder += extract("muse_journal.c", "_Static_assert")
    return (ROOT / "tests/journal_host.c").read_text().replace("/* STORE */", store).replace(
        "/* RECORDER */", recorder)


def ui_harness():
    ui = extract("muse_settings_ui.c", "typedef struct {\n    lv_obj_t *status, *main, *label, *send,", "/* All controls stay")
    ui += extract("muse_settings_ui.c", "void muse_notes_tile_visible(", "\n#endif\n\nstatic void build_sound_page")
    return (ROOT / "tests/notes_ui.c").read_text().replace("/* NOTES_UI */", ui)


def opus_flags(src):
    config = (COMP / "libopus/opus_config.cmake").read_text()
    sources = re.search(r"set\(MG_OPUS_CELT_SOURCES\s+([^)]+)", config)[1].split()
    defs = re.search(r"set\(MG_OPUS_DEFS\s+([^)]+)", config)[1].split()
    return ["-DREAL_OPUS", *["-D" + d for d in defs],
            *["-I" + str(src / p) for p in ("include", "celt", "silk", ".")],
            "-I" + str(COMP / "muse_gadget_ble"), COMP / "muse_gadget_ble/mg_opus.c",
            *[src / s for s in sources], "-lm"]


class Journal(unittest.TestCase):
    def check_ogg(self, body, frames, real):
        self.assertEqual(body["session_id"], "07070707-0707-4707-8707-070707070707")
        self.assertEqual(body["device_id"], "gadget-test")
        self.assertEqual(body["output_modality"], "text")
        text, audio = body["items"]
        self.assertEqual(text, {"type": "text", "text": body["message"]})
        self.assertIn("transcript", text["text"])
        self.assertIn("summar", text["text"])
        self.assertNotIn("part ", text["text"])
        self.assertEqual(audio["type"], "file")
        self.assertEqual(audio["filename"], "voice_note.ogg")
        self.assertEqual(audio["mime_type"], "audio/ogg")
        blob = base64.b64decode(audio["data_base64"], validate=True)
        self.assertLess(len(blob), 2 * 1024 * 1024)
        # Independent Ogg checksum table and page parser.
        table = []
        for i in range(256):
            x = i << 24
            for _ in range(8):
                x = ((x << 1) ^ (0x04c11db7 if x >> 31 else 0)) & 0xffffffff
            table.append(x)
        offset = count = 0
        for page in range(2 + (frames + 49) // 50):
            sig, version, flags, granule, serial, seq, crc, n = struct.unpack_from(
                "<4sBBQIIIB", blob, offset)
            self.assertEqual((sig, version, seq), (b"OggS", 0, page))
            if not page:
                stream = serial
            self.assertEqual(serial, stream)
            lengths = blob[offset+27:offset+27+n]
            end = offset + 27 + n + sum(lengths)
            payload = blob[offset+27+n:end]
            self.assertEqual(len(payload), sum(lengths))
            check = 0
            for b in blob[offset:offset+22] + bytes(4) + blob[offset+26:end]:
                check = ((check << 8) & 0xffffffff) ^ table[(check >> 24) ^ b]
            self.assertEqual(check, crc)
            if page == 0:
                self.assertEqual(payload, struct.pack("<8sBBHIhB", b"OpusHead", 1, 1, 0, 16000, 0, 0))
            elif page == 1:
                self.assertTrue(payload.startswith(b"OpusTags"))
            else:
                size = min(frames-count, 50)
                self.assertEqual(lengths, bytes([25])*size)
                self.assertEqual(payload[::25], bytes([0xb8])*size)
                if not real:
                    self.assertEqual(payload, (b"\xb8"+bytes([9])*24)*size)
                count += n
            self.assertEqual(flags, 2 if page == 0 else 4 if count == frames else 0)
            self.assertEqual(granule, count * 960)
            offset = end
        self.assertEqual((offset, count), (len(blob), frames))
        if frames == 74240:
            self.assertEqual(len(blob), 1970430)
            if real and os.getenv("MUSE_TEST_FULL_NOTE"):
                decoded = subprocess.run(
                    ["ffmpeg", "-v", "error", "-xerror", "-i", "pipe:0", "-ac", "1",
                     "-ar", "16000", "-f", "s16le", "pipe:1"],
                    input=blob, stdout=subprocess.PIPE, check=True, timeout=90).stdout
                self.assertEqual(len(decoded), frames * 320 * 2)
                self.assertTrue(any(decoded[-640:]))

    def test_note_volume_drag(self):
        guard = extract("muse_ui.c", "static bool volume_swipe_allowed(", "static void volume_hint_opacity")
        release = extract("muse_ui.c", "static void finish_volume_swipe(", "/* A board's own volume control")
        # Leave LVGL fade scheduling out of this host harness.
        release = release[:release.index("        lv_anim_t fade;")] + release[release.index("    }\n    s_volume_swipe.tracking"):]
        events = extract("muse_ui.c", "static void skip_volume_click(", "#if CONFIG_MUSE_WAKEWORD_ENABLE")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "gestures.inc").write_text(guard + release + "#if CONFIG_MUSE_LONG_NOTES\n" + events)
            exe = Path(tmp) / "drag"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", M, "-I", tmp,
                            ROOT / "tests/notes_volume.c", "-o", exe], check=True)
            subprocess.run([exe], check=True)

    def test_swipe_page_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "controls.c"
            source.write_text(ui_harness())
            exe = Path(tmp) / "controls"
            for c, square in ((0, 0), (1, 0), (0, 1)):
                subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", M,
                                f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_175C={c}",
                                f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_18={square}", source, "-o", exe], check=True)
                subprocess.run([exe], check=True, timeout=10)

    def test_square_note_directory(self):
        self.run_journal("-DCONFIG_MUSE_AMOLED_BT_VOICE=1")

    def test_offline_capture_recovery_and_manual_send(self):
        self.run_journal()

    def run_journal(self, *config):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "journal.c"
            source.write_text(harness())
            exe = Path(tmp) / "journal"
            real = os.environ.get("MUSE_TEST_OPUS_SRC")
            flags = opus_flags(Path(real)) if real else []
            subprocess.run(["cc", "-std=gnu11", "-O2", "-I", M, source, "-o", exe, *config, *flags],
                           check=True, timeout=180)
            parts = subprocess.check_output([exe], timeout=120).splitlines()
        self.assertEqual(len(parts), 6)
        self.check_ogg(json.loads(parts.pop(0)), 6501, real)
        full = not real or os.getenv("MUSE_TEST_FULL_NOTE")
        self.check_ogg(json.loads(parts.pop()), 74240 if full else 51, real)
        frames = 0
        for n, line in enumerate(parts, 1):
            body = json.loads(line)
            self.assertEqual(body["session_id"], "07070707-0707-4707-8707-070707070707")
            self.assertEqual(body["device_id"], "gadget-test")
            self.assertEqual(body["output_modality"], "text")
            text, audio = body["items"]
            self.assertEqual(text, {"type": "text", "text": body["message"]})
            self.assertIn(f"part {n} of 4", text["text"])
            self.assertIn("transcript", text["text"])
            self.assertEqual("Then summarise" in text["text"], n == 4)
            self.assertEqual(audio["mime_type"], "audio/wav")
            wav = base64.b64decode(audio["data_base64"], validate=True)
            self.assertLessEqual(len(wav), 2 * 1024 * 1024)
            if os.environ.get("MUSE_COMPARE_SDK"):
                from musegadget.link_client import LinkSession

                async def capture(request):
                    return request

                local = SimpleNamespace(_device=SimpleNamespace(node_id="gadget-test"), _post_chat=capture)
                expected = asyncio.run(LinkSession.send_voice(
                    local, wav, body["session_id"], message=body["message"], output_modality="text"))
                self.assertEqual(body, expected)
            with wave.open(io.BytesIO(wav)) as clip:
                self.assertEqual(clip.getparams()[:3], (1, 2, 16000))
                self.assertEqual(clip.getnframes(), [1645, 1605, 1625, 1626][n-1] * 320)
                frames += clip.getnframes()
                raw = clip.readframes(clip.getnframes())
                self.assertEqual(len(raw), len(wav)-44)
                if real:
                    self.assertTrue(any(raw))
        self.assertEqual(frames, 6501 * 320)
