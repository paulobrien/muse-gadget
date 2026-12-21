import { fingerprint, management } from "./access.js";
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

// The SDK uses this exact order for bits in the coverage mask.
export const kinds = ["idle","waking","working","making_something","waiting_for_subagents","milestone_level_up"];
const loops = [1,0,1,1,1,0];
const budgets = [192,116,160,116,116,116].map(k => k * 1024);
const binary = {"Content-Type":"application/octet-stream", "Cache-Control":"private, no-store, no-transform"};
const ok = (pack,hit) => new Response(pack, {headers:{...binary,"X-Avatar-Cache":hit ? "hit" : "miss"}});
const empty = () => new Response(null,{status:204,headers:binary});

export function validPack(bytes, key, expected=1) {
  if (!(bytes instanceof ArrayBuffer) || bytes.byteLength < 94 || bytes.byteLength > 1048576 ||
      !Number.isInteger(expected) || expected < 1 || expected > 63) return false;
  const view = new DataView(bytes);
  const data = new Uint8Array(bytes);
  const source = Array.from(data.subarray(28,60), b => b.toString(16).padStart(2,"0")).join("");
  const u16 = pos => view.getUint16(pos,true);
  const u32 = pos => view.getUint32(pos,true);
  if (source !== key || new TextDecoder().decode(data.subarray(0,8)) !== "MAVPK01\0" ||
      u32(8) !== data.length || u16(12) !== 192 || u16(14) !== 192 ||
      u16(16) !== 16 || u32(20) !== expected || u16(18) > kinds.length ||
      u32(60) !== crc(data.subarray(0,60)) || u32(24) !== crc(data.subarray(64))) return false;
  let seen = 0, pos = 64;
  for (let c = 0; c < u16(18); c++) {
    if (pos + 16 > data.length) return false;
    const kind = u16(pos), frames = u32(pos+4), end = pos+16+u32(pos+8);
    if (kind >= kinds.length || (seen & (1 << kind)) || u16(pos+2) !== loops[kind] ||
        !frames || frames > 160 || end > data.length || u32(pos+12) !== crc(data.subarray(pos+16,end))) return false;
    seen |= 1 << kind;
    pos += 16;
    for (let i=0; i < frames; i++) {
      if (pos + 14 > end) return false;
      const size = u32(pos);
      if (size < 6 || size > 32768 || pos + 8 + size > end ||
          view.getUint32(pos+8) !== 1 || data[pos+12] !== 9 ||
          u32(pos+4) !== crc(data.subarray(pos+8,pos+8+size))) return false;
      pos += 8+size;
    }
    if (pos !== end) return false;
  }
  return pos === data.length && seen === expected;
}

// The converter returns one independent IDR-starting stream in an idle envelope.
// Retain its frame CRCs, assign the requested role, and reseal the full pack.
export function assemble(key,mask,parts) {
  if (!Number.isInteger(mask) || mask < 1 || mask > 63) return null;
  let length=64, count=0;
  for (let i=0;i<kinds.length;i++) {
    if (!(mask & (1<<i))) continue;
    if (!validPack(parts[i],key) || parts[i].byteLength > budgets[i]) return null;
    length+=parts[i].byteLength-64;
    count++;
  }
  if (length>1048576) return null;
  const data=new Uint8Array(length), view=new DataView(data.buffer);
  data.set(new Uint8Array(parts[kinds.findIndex((_,i)=>mask&(1<<i))],0,64));
  view.setUint32(8,length,true);
  view.setUint16(18,count,true);
  view.setUint32(20,mask,true);
  let pos=64;
  for (let i=0;i<kinds.length;i++) {
    if (!(mask & (1<<i))) continue;
    const block=new Uint8Array(parts[i],64);
    data.set(block,pos);
    view.setUint16(pos,i,true);
    view.setUint16(pos+2,loops[i],true);
    pos+=block.length;
  }
  view.setUint32(24,crc(data.subarray(64)),true);
  view.setUint32(60,crc(data.subarray(0,60)),true);
  return data.buffer;
}

async function read(bucket,path,limit=1048576) {
  const item=await bucket.get(path);
  if (!item) return null;
  if (item.size>limit) {
    await item.body?.cancel();
    return null;
  }
  const bytes=await item.arrayBuffer();
  return bytes.byteLength<=limit ? bytes : null;
}

async function storeClip(request,env,encode,key,path,kind) {
  const size=Number(request.headers.get("content-length"));
  if (size<12 || size>maxClip || !Number.isInteger(size)) return fail(413);
  if (request.headers.get("Content-Type")!=="video/mp4") return fail(415);
  const content=await request.arrayBuffer();
  if (content.byteLength!==size || new DataView(content).getUint32(4)!==0x66747970) return fail(400);
  const encoded=await encode(key,content,kind);
  if (!encoded.ok) return fail(encoded.status===422 ? 422 : 503);
  const pack=await encoded.arrayBuffer();
  if (!validPack(pack,key)) return fail(502);
  if (kind!==undefined && pack.byteLength>budgets[kind]) return fail(422);
  await env.PACKS.put(path,pack);
  return kind===undefined ? ok(pack,false) : empty();
}

export async function handle(request,env,encode) {
  const { pathname }=new URL(request.url);
  if (pathname==="/health" && request.method==="GET") return new Response("ok");
  if (pathname.startsWith("/v1/invites")) return management(request,env,pathname,authorized);
  const auth=request.headers.get("Authorization");
  if (await authorized(auth,env.DEVICE_KEY)) return serve(request,env,encode,pathname);
  if (!env.ACCESS || !/^[a-f0-9]{64}$/.test(env.ADMIN_KEY||"") || env.ADMIN_KEY===env.DEVICE_KEY ||
      !/^Bearer [a-f0-9]{64}$/.test(auth||"")) return fail(401);
  const device=await fingerprint(auth.slice(7));
  const access=env.ACCESS.getByName("registry");
  const grant=await access.reserve(device,"requests",1);
  if (grant.status!==200) return fail(grant.status);
  // Wrap all object operations, including the legacy idle API. Keep the existing
  // lifecycle prefix, but never consult the owner's or another guest's files.
  const prefix="v1/idle/guests/"+grant.id+"/";
  const reserve=async (kind,count) => {
    const result=await access.reserve(device,kind,count);
    if (result.status!==200) throw fail(result.status);
  };
  const PACKS={
    get:path=>env.PACKS.get(prefix+path),
    async put(path,pack) {
      await reserve("dailyBytes",pack.byteLength);
      await env.PACKS.put(prefix+path,pack);
    }
  };
  try {
    return await serve(request,{PACKS},async (...args)=>{
      await reserve("conversions",1);
      return encode(...args);
    },pathname);
  } catch (error) {
    if (error instanceof Response) return error;
    throw error;
  }
}

async function serve(request,env,encode,pathname) {
  if (!["GET","PUT"].includes(request.method)) return fail(405);
  const old=/^\/v1\/idle\/([0-9a-f]{64})$/.exec(pathname);
  if (old) {
    const key=old[1], path="v1/idle/"+key+".mav";
    const pack=await read(env.PACKS,path);
    if (validPack(pack,key)) return ok(pack,true);
    if (request.method==="GET") return fail(404);
    return storeClip(request,env,encode,key,path);
  }
  const route=/^\/v2\/(clip|pack)\/([0-9a-f]{64})\/(0|[1-9][0-9]?)$/.exec(pathname);
  if (!route) return fail(404);
  const [,action,key,arg]=route, number=Number(arg);
  // Nested path deliberately retains the existing 30-day object lifecycle.
  const base="v1/idle/v2/"+key+"/";
  const clipPath=i => base+"clip-"+i+".mav";
  if (action==="clip") {
    if (request.method!=="PUT") return fail(405);
    if (number>=kinds.length) return fail(400);
    const path=clipPath(number);
    if (validPack(await read(env.PACKS,path,budgets[number]),key)) return empty();
    return storeClip(request,env,encode,key,path,number);
  }
  if (request.method!=="GET") return fail(405);
  const mask=number;
  if (mask<1 || mask>63) return fail(400);
  const path=base+"pack-"+mask+".mav";
  const cached=await read(env.PACKS,path);
  if (validPack(cached,key,mask)) return ok(cached,true);
  const parts=await Promise.all(kinds.map((_,i) =>
    mask&(1<<i) ? read(env.PACKS,clipPath(i),budgets[i]) : null));
  let missing=0;
  for (let i=0;i<kinds.length;i++)
    if ((mask&(1<<i)) && !validPack(parts[i],key)) missing|=1<<i;
  if (missing) return new Response(new Uint8Array([missing]),{status:404,headers:binary});
  const pack=assemble(key,mask,parts);
  if (!validPack(pack,key,mask)) return fail(502);
  await env.PACKS.put(path,pack);
  return ok(pack,false);
}
