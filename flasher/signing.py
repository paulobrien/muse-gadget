"""Local release keys. Neither private key is written to disk unprotected."""
import ctypes
import hashlib
import os
from pathlib import Path
import struct

from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, rsa

PUBLIC = Path(__file__).resolve().parents[1] / "sdk/esp32/main/community_keys.h"


def protect(data, *, decrypt=False):
    # Windows DPAPI, user scope. No password, CLI secret or temporary PEM.
    class Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("ptr", ctypes.c_void_p)]

    buf = ctypes.create_string_buffer(data)
    src = Blob(len(data), ctypes.addressof(buf))
    dst = Blob()
    crypt = ctypes.windll.crypt32
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dst)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(dst.ptr, dst.size)
    finally:
        ctypes.memset(dst.ptr, 0, dst.size)
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(dst.ptr))


def header(app, feed):
    der = app.public_key().public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)
    point = feed.public_key().public_bytes(ser.Encoding.X962, ser.PublicFormat.UncompressedPoint)
    rows = ["    " + ", ".join(f"0x{x:02x}" for x in point[i:i+12]) + "," for i in range(0, len(point), 12)]
    return ("// SPDX-License-Identifier: Apache-2.0\n#pragma once\n"
            f"// App signing SPKI SHA-256 {hashlib.sha256(der).hexdigest()}\n"
            "static const unsigned char community_feed_key[] = {\n" + "\n".join(rows) + "\n};\n")


def keys(create=False):
    path = Path(os.environ["LOCALAPPDATA"]) / "MuseGadget/Signing/community-v1.dpapi"
    if create:
        if path.exists() or PUBLIC.exists():
            raise SystemExit("Existing key or public header. Refusing to replace it.")
        app = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        feed = ec.generate_private_key(ec.SECP256R1())
        a, b = (k.private_bytes(ser.Encoding.DER, ser.PrivateFormat.PKCS8, ser.NoEncryption())
                for k in (app, feed))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(protect(struct.pack("<I", len(a)) + a + b))
        if protect(path.read_bytes(), decrypt=True) != struct.pack("<I", len(a)) + a + b:
            raise SystemExit("Key storage check failed.")
        with PUBLIC.open("x", encoding="ascii", newline="\n") as f:
            f.write(header(app, feed))
    raw = protect(path.read_bytes(), decrypt=True)
    n, = struct.unpack_from("<I", raw)
    pair = tuple(ser.load_der_private_key(d, None) for d in (raw[4:4+n], raw[4+n:]))
    if PUBLIC.read_text(encoding="ascii") != header(*pair):
        raise SystemExit("Signing identity differs from the SDK trust anchor.")
    return pair


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true")
    keys(parser.parse_args().init)
    print("Verified both protected keys against the public firmware header.")
