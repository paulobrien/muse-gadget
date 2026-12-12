const maxClip = 2 * 1024 * 1024;
const utf8 = new TextEncoder();
const fail = status => new Response(null, {status, headers: {"Cache-Control": "no-store"}});

async function authorized(header, key) {
  if (!/^[a-f0-9]{64}$/.test(key || "") || header?.length !== 71) return false;
  const mac = await crypto.subtle.importKey("raw", utf8.encode(key),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
  const expected = await crypto.subtle.sign("HMAC", mac, utf8.encode("Bearer " + key));
  return crypto.subtle.verify("HMAC", mac, expected, utf8.encode(header));
}

const crcTable = Uint32Array.from({length: 256}, (_, n) => {
  for (let i = 0; i < 8; i++) n = (n >>> 1) ^ ((n & 1) ? 0xedb88320 : 0);
  return n;
});

function crc(data) {
  let value = -1;
  for (const byte of data) value = crcTable[(value ^ byte) & 255] ^ (value >>> 8);
  return ~value >>> 0;
}

export function validPack(bytes, key) {
  if (bytes.byteLength < 94 || bytes.byteLength > 1048576) return false;
  const view = new DataView(bytes);
  const source = Array.from(new Uint8Array(bytes, 28, 32), b => b.toString(16).padStart(2, "0")).join("");
  const data = new Uint8Array(bytes);
  const u16 = pos => view.getUint16(pos, true);
  const u32 = pos => view.getUint32(pos, true);
  if (source !== key || new TextDecoder().decode(bytes.slice(0,8)) !== "MAVPK01\0" ||
      u32(8) !== data.length || u16(12) !== 192 || u16(14) !== 192 ||
      u16(16) !== 16 || u16(18) !== 1 || u32(20) !== 1 ||
      u32(60) !== crc(data.subarray(0,60)) || u32(24) !== crc(data.subarray(64)) ||
      u16(64) !== 0 || u16(66) !== 1 || !u32(68) || u32(68) > 160 ||
      u32(72) !== data.length - 80 || u32(76) !== crc(data.subarray(80))) return false;
  let pos = 80;
  for (let i = 0; i < u32(68); i++) {
    if (pos + 14 > data.length) return false;
    const size = u32(pos);
    if (size < 6 || size > 32768 || pos + 8 + size > data.length ||
        view.getUint32(pos + 8) !== 1 || data[pos + 12] !== 9 ||
        u32(pos + 4) !== crc(data.subarray(pos + 8, pos + 8 + size))) return false;
    pos += 8 + size;
  }
  return pos === data.length;
}

export async function handle(request, env, encode) {
  const { pathname } = new URL(request.url);
  if (pathname === "/health" && request.method === "GET") return new Response("ok");
  if (!(await authorized(request.headers.get("Authorization"),env.DEVICE_KEY))) return fail(401);
  if (!["GET","PUT"].includes(request.method)) return fail(405);
  const key = /^\/v1\/idle\/([0-9a-f]{64})$/.exec(pathname)?.[1];
  if (!key) return fail(404);
  const object = "v1/idle/" + key + ".mav";
  const cached = await env.PACKS.get(object);
  let pack;
  if (cached) pack = await cached.arrayBuffer();
  const hit = !!pack && validPack(pack,key);
  if (!hit) {
    if (request.method === "GET") return fail(404);
    const size = Number(request.headers.get("content-length"));
    if (size < 12 || size > maxClip || !Number.isInteger(size)) return fail(413);
    if (request.headers.get("Content-Type") !== "video/mp4") return fail(415);
    const content = await request.arrayBuffer();
    if (content.byteLength !== size || new DataView(content).getUint32(4) !== 0x66747970) return fail(400);
    const encoded = await encode(key, content);
    if (!encoded.ok) return fail(encoded.status === 422 ? 422 : 503);
    pack = await encoded.arrayBuffer();
    if (!validPack(pack,key)) return fail(502);
    await env.PACKS.put(object,pack);
  }
  return new Response(pack, { headers: {
    "Content-Type": "application/octet-stream", "Cache-Control": "private, no-store, no-transform",
    "X-Avatar-Cache": hit ? "hit" : "miss"
  }});
}
