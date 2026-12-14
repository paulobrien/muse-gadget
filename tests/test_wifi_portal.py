"""Run the firmware's HTTP and DNS handlers offline with a host C compiler."""
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "sdk/esp32/main"
HOST = "192.168.4.1"


@unittest.skipUnless(shutil.which("gcc") and os.name == "posix", "requires a POSIX host with gcc")
class PortalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.exe = Path(temp.name) / "portal"
        (cls.exe.parent / "sdkconfig.h").write_text(
            "#define CONFIG_MUSE_BOARD_WAVESHARE_S3_18 1\n#define CONFIG_LV_USE_QRCODE 1\n")
        subprocess.run(["gcc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        "-I", SRC, SRC / "portal_wire.c", SRC / "portal_server.c",
                        HERE / "portal_fixture.c", "-o", cls.exe], check=True)

    def start(self, name="", password=""):
        self.proc = subprocess.Popen([self.exe], stdout=subprocess.PIPE,
                                     env=dict(os.environ, TEST_SSID=name, TEST_KEY=password))
        self.addCleanup(self.proc.stdout.close)
        self.addCleanup(self.proc.wait, 3)
        self.addCleanup(self.proc.terminate)
        self.assertEqual(self.proc.stdout.readline(), b"ready\n")

    def http(self, path, status, body=None, **extra):
        headers = {"Host": HOST, "X-Muse-Setup": "test", **extra}
        conn = http.client.HTTPConnection("127.0.0.1", 18080, timeout=2)
        try:
            conn.request("GET" if body is None else "POST", path, body, headers)
            response = conn.getresponse()
            self.assertEqual(response.status, status)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            if status == 302:
                self.assertEqual(response.getheader("Location"), "http://" + HOST + "/")
            return response.read()
        finally:
            conn.close()

    def test_dns_and_page(self):
        self.start()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.settimeout(2)
            for kind in (1, 28):
                question = bytes.fromhex("12340100000100000000000001780000") + bytes([kind, 0, 1])
                udp.sendto(question, ("127.0.0.1", 15353))
                response = udp.recv(512)
                self.assertEqual(response[:2], b"\x12\x34")
                self.assertEqual(response[7], int(kind == 1))
                if kind == 1:
                    self.assertEqual(response[-4:], socket.inet_aton(HOST))
        for path in ("/generate_204", "/hotspot-detect.html", "/connecttest.txt"):
            self.http(path, 302, Host="probe.invalid")
        self.assertEqual(self.http("/", 200), b"phone page")
        self.assertEqual(json.loads(self.http("/networks", 200))["ticket"], "test")

    def test_join_before_save(self):
        folder = self.exe.parent
        app = (SRC / "app.c").read_text()
        start = app.index("muse_portal_state_t app_portal_try_wifi(")
        (folder / "join_under_test.c").write_text(app[start:app.index("\n}", start)+2])
        subprocess.run(["gcc", "-std=gnu11", "-Wall", "-Werror", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        "-I", folder, "-I", SRC, "-I", SRC.parent / "components/muse",
                        HERE / "portal_join_fixture.c", "-o", folder / "join"], check=True)
        subprocess.run([folder / "join"], check=True, timeout=5)

    def test_phone_timer_outlives_idle_menu(self):
        folder = self.exe.parent
        muse = SRC.parent / "components/muse"
        ui = (muse / "muse_ui.c").read_text()
        settings = (muse / "muse_settings_ui.c").read_text()
        radio = (SRC / "wifi_portal.c").read_text()

        def function(source, signature):
            start = source.index(signature)
            return source[start:source.index("\n}", start)+2]

        (folder / "timers_under_test.c").write_text("\n".join([
            next(line for line in ui.splitlines() if line.startswith("#define MENU_IDLE_CLOSE_MS ")),
            function(radio, "static bool active_locked("),
            function(radio, "bool muse_portal_active("),
            function(radio, "void muse_portal_view("),
            function(settings, "static const char *phone_message("),
            function(settings, "static void tick_phone("),
            function(radio, "static muse_portal_state_t serve("),
        ]))
        subprocess.run(["gcc", "-std=gnu11", "-Wall", "-Werror", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        "-I", folder, "-I", SRC, "-I", muse,
                        HERE / "portal_timer_fixture.c", "-o", folder / "timer"], check=True)
        subprocess.run([folder / "timer"], check=True, timeout=5)

    def test_bad_submissions(self):
        self.start()
        for body in (b"", b"\x00a", b"\x02a", b"\x01\xff", b"\x02a\x00", b"\x01bshort",
                     b"\x21"+b"a"*33, b"\x01a"+b"g"*64, b"\x01a"+b"a"*65):
            self.http("/join", 400, body)
        for headers in ({"Host": "example.org"}, {"Origin": "https://example.org"},
                        {"X-Muse-Setup": "stale"}, {"Transfer-Encoding": "chunked"}):
            self.http("/join", 400, b"\x01a", **headers)
        self.http("/", 200)

    def test_valid(self):
        for name, password in [("Coffee", ""), (" Café & <test> ", "p+ass & #123 "), ("x"*32, "a"*64)]:
            with self.subTest(name=name):
                self.start(name, password)
                data = bytes([len(name.encode())]) + name.encode() + password.encode()
                self.http("/join", 202, data, Origin="http://" + HOST)
                self.assertEqual(self.proc.wait(timeout=3), 0)


if __name__ == "__main__":
    unittest.main()
