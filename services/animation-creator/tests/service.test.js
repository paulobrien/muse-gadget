import test from "node:test";
import assert from "node:assert/strict";
import { crc32 } from "node:zlib";
import { handle, validPack, kinds, assemble } from "../worker/service.js";
import { DatabaseSync } from "node:sqlite";
import { Registry, fingerprint, limits } from "../worker/access.js";

const key = "bc".repeat(32);
const token = "67".repeat(32);
const url = "https://example.test/v1/idle/" + key;
const clip = Buffer.from("0000000c6674797069736f6d","hex");

function makePack() {
  const b = Buffer.alloc(94);
  b.write("MAVPK01");
  for (const [pos, n] of [[12,192],[14,192],[16,16],[18,1],[66,1]]) b.writeUInt16LE(n,pos);
  b.write(key,28,"hex");
  b.set([0,0,0,1,9,16],88);
  for (const [pos, n] of [[8,94],[20,1],[68,1],[72,14],[80,6],[84,crc32(b.subarray(88))]])
    b.writeUInt32LE(n,pos);
  for (const [pos, start, end] of [[76,80],[24,64],[60,0,60]])
    b.writeUInt32LE(crc32(b.subarray(start,end)),pos);
  return b.buffer;
}
function fixture() {
  const objects = new Map();
  const env = {DEVICE_KEY: token, PACKS: {
    get: async k => objects.has(k) ? new Response(objects.get(k)) : null,
    put: async (k, bytes) => objects.set(k,bytes)
  }};
  let count = 0;
  function call(method, options={}, convert=() => new Response(makePack()), path=url) {
    const headers = {Authorization:"Bearer " + token, "Content-Length":String(clip.length),
      "Content-Type":"video/mp4", ...options};
    const req = new Request(path, {method, headers, body:method === "PUT" ? clip : null});
    return handle(req,env,(source,bytes,kind) => {
      count++;
      assert.equal(source,key);
      assert.deepEqual(Buffer.from(bytes),clip);
      return convert(kind);
    });
  }
  return {call, env, objects, conversions:() => count};
}
function hosted() {
  const f=fixture(), db=new DatabaseSync(":memory:");
  const registry=new Registry({
    sql:{exec(sql,...args) {
      const rows=db.prepare(sql).all(...args);
      return {toArray:()=>rows};
    }},
    transactionSync(fn) {
      db.exec("BEGIN");
      try { const value=fn(); db.exec("COMMIT"); return value; }
      catch(e) { db.exec("ROLLBACK"); throw e; }
    }
  });
  const admin="ab".repeat(32);
  f.env.ADMIN_KEY=admin;
  f.env.ACCESS={getByName:()=>registry};
  const api=(path="",secret=admin,body,method="POST")=>handle(new Request("https://example.test/v1/invites"+path,
    {method,body,headers:{Authorization:"Bearer "+secret,"Content-Length":String(body?.length||0)}}),f.env);
  const redeem=async (invite,guest)=>api("/redeem",invite,await fingerprint(guest));
  const create=async ()=> (await api()).json();
  return {...f,registry,api,create,redeem};
}
test("invites require a distinct admin key, expire and permit only same-device retries",async()=>{
  const {api,create,redeem,registry}=hosted();
  assert.equal((await api("",token)).status,401);
  assert.equal((await api("/redeem","",undefined,"OPTIONS")).status,204);
  const {secret,id,expires}=await create();
  const results=await Promise.all([redeem(secret,"12".repeat(32)),redeem(secret,"34".repeat(32))]);
  assert.deepEqual(results.map(r=>r.status).sort(),[204,403]);
  assert.equal((await redeem(secret,results[0].ok?"12".repeat(32):"34".repeat(32))).status,204);
  const list=await (await api("",undefined,undefined,"GET")).json();
  assert.equal(list[0].id,id);
  assert.equal(JSON.stringify(list).includes(secret),false);
  const next=await create();
  assert.equal(registry.redeem(await fingerprint(next.secret),"89".repeat(32),next.expires),false);
  assert.ok(expires>Date.now());
});
test("owner and guests never share cache entries and revocation is immediate",async()=>{
  const {call,api,create,redeem,objects,conversions}=hosted();
  const a=await create(), b=await create(), one="12".repeat(32), two="34".repeat(32);
  const guest=(key,method="GET",path)=>call(method,{Authorization:"Bearer "+key},undefined,path);
  assert.equal((await guest(one)).status,401);
  await redeem(a.secret,one); await redeem(b.secret,two);
  for(const who of [token,one,two]) {
    assert.equal((await guest(who)).status,404);
    assert.equal((await guest(who,"PUT")).status,200);
    assert.equal((await guest(who)).status,200);
  }
  assert.equal(objects.size,3);
  assert.equal(conversions(),3);
  const v2="https://example.test/v2/";
  assert.equal((await guest(one,"PUT",v2+"clip/"+key+"/0")).status,204);
  assert.equal((await guest(one,"GET",v2+"pack/"+key+"/1")).status,200);
  assert.equal((await guest(two,"GET",v2+"pack/"+key+"/1")).status,404);
  assert.equal((await api("/"+a.id+"/revoke")).status,204);
  assert.equal((await redeem(a.secret,one)).status,403);
  assert.equal((await guest(one)).status,401);
  assert.equal((await guest(two)).status,200);
  assert.equal((await guest(token)).status,200);
});
test("limits apply to conversion attempts, storage and requests independently",async()=>{
  const {call,create,redeem,registry,conversions}=hosted();
  const a=await create(), guest="12".repeat(32), hash=await fingerprint(guest);
  await redeem(a.secret,guest);
  registry.reserve(hash,"conversions",limits.conversions);
  const headers={Authorization:"Bearer "+guest};
  assert.equal((await call("PUT",headers)).status,429);
  assert.equal(conversions(),0);
  registry.reserve(hash,"requests",limits.requests-1);
  assert.equal((await call("GET",headers)).status,429);
  assert.equal((await call("GET")).status,404);
  const day=86400000;
  for(let i=0;i<8;i++) {
    assert.equal(registry.reserve(hash,"dailyBytes",limits.dailyBytes,Date.now()+i*day).status,200);
    assert.equal(registry.reserve(hash,"dailyBytes",1,Date.now()+i*day).status,429);
  }
  assert.equal(registry.reserve(hash,"dailyBytes",1,Date.now()+8*day).status,429);
  assert.equal(registry.reserve(hash,"dailyBytes",1,Date.now()+31*day).status,200);
});
test("requires a configured secret and matching credential before touching storage", async () => {
  const {call,env} = fixture();
  env.PACKS = null;
  for (const Authorization of ["","Bearer " + key,"Basic " + token])
    assert.equal((await call("GET",{Authorization})).status,401);
  delete env.DEVICE_KEY;
  assert.equal((await call("GET")).status,401);
});
test("GET miss, one conversion, then GET and PUT both hit", async () => {
  const {call,objects,conversions} = fixture();
  assert.equal((await call("GET")).status,404);
  for (const [method,expected] of [["PUT","miss"],["GET","hit"],["PUT","hit"]]) {
    const result = await call(method);
    assert.equal(result.headers.get("X-Avatar-Cache"),expected);
    assert.deepEqual(await result.arrayBuffer(),makePack());
  }
  assert.equal(objects.size,1);
  assert.equal(conversions(),1);
});
test("rejects oversized, truncated and non-video requests before encoding", async () => {
  const {call,conversions} = fixture();
  assert.equal((await call("PUT",{"Content-Length":"2097153"})).status,413);
  assert.equal((await call("PUT",{"Content-Type":"text/plain"})).status,415);
  assert.equal((await call("PUT",{"Content-Length":"18"})).status,400);
  assert.equal(conversions(),0);
});
test("never cache failures, damaged output or a mismatched source", async () => {
  const {call,objects} = fixture();
  const bad = makePack();
  new Uint8Array(bad)[93] ^= 1;
  assert.equal(validPack(makePack(),token),false);
  assert.equal((await call("PUT",{},()=>new Response(bad))).status,502);
  assert.equal((await call("PUT",{},()=>new Response(null,{status:422}))).status,422);
  assert.equal(objects.size,0);
  objects.set("v1/idle/"+key+".mav",bad);
  assert.equal((await call("GET")).status,404);
  assert.equal((await call("PUT")).status,200);
});

const v2=(action, n, hash=key) => "https://example.test/v2/"+action+"/"+hash+"/"+n;
function multi() {
  const state=fixture();
  return {...state,
    get:(mask,hash)=>state.call("GET",{},undefined,v2("pack",mask,hash)),
    put:(kind,convert)=>state.call("PUT",{},convert,v2("clip",kind))};
}
test("all six roles, resumable uploads, cache hits and isolated legacy requests", async () => {
  const {get,put,call,conversions}=multi();
  assert.deepEqual(kinds,["idle","waking","working","making_something","waiting_for_subagents","milestone_level_up"]);
  let missing=63;
  for (const kind of [2,3,1,0,5,4]) {
    const response=await get(63);
    assert.equal(response.status,404);
    assert.deepEqual([...new Uint8Array(await response.arrayBuffer())],[missing]);
    assert.equal((await put(kind, i=>{assert.equal(i,kind);return new Response(makePack());})).status,204);
    assert.equal((await put(kind)).status,204);
    missing &= ~(1<<kind);
  }
  const complete=await get(63);
  assert.equal(complete.status,200);
  const buf=await complete.arrayBuffer();
  assert.equal(validPack(buf,key,63),true);
  const bytes=Buffer.from(buf);
  assert.equal(bytes.readUInt16LE(18),6);
  for(let i=0;i<6;i++){
    assert.equal(bytes.readUInt16LE(64+30*i),i);
    assert.equal(bytes.readUInt16LE(66+30*i),[1,0,1,1,1,0][i]);
  }
  assert.equal((await get(63)).headers.get("X-Avatar-Cache"),"hit");
  assert.equal((await get(63,token)).status,404);
  assert.equal((await call("GET")).status,404);
  assert.equal(conversions(),6);
});
test("all nonempty subsets match their own revision and mask", async ()=>{
  const parts=kinds.map(()=>makePack());
  for(let mask=1;mask<=63;mask++) {
    const data=assemble(key,mask,parts);
    assert.equal(validPack(data,key,mask),true);
    assert.equal(validPack(data,key,mask^2),false);
    assert.equal(validPack(data,token,mask),false);
    new Uint8Array(data)[data.byteLength-1]^=1;
    assert.equal(validPack(data,key,mask),false);
  }
  assert.equal(assemble(key,63,parts.slice(0,5)),null);
  assert.equal(assemble(key,0,parts),null);
  assert.equal(assemble(key,65,parts),null);
});
test("a failed conversion leaves already-encoded clips and smaller valid packs intact", async ()=>{
  const {put,get,objects}=multi();
  await put(0);
  assert.equal((await get(1)).status,200);
  assert.equal((await put(2,()=>new Response(null,{status:422}))).status,422);
  assert.equal((await get(5)).status,404);
  assert.equal((await get(1)).status,200);
  await put(2);
  const pack=await (await get(5)).arrayBuffer();
  assert.ok(validPack(pack,key,5));
  for (const [k,b] of objects) if (k.endsWith("pack-5.mav")||k.endsWith("clip-2.mav")) new Uint8Array(b)[0]^=1;
  const res=await get(5);
  assert.equal(res.status,404);
  assert.deepEqual([...new Uint8Array(await res.arrayBuffer())],[4]);
});
test("v2 validates auth, routes, masks, methods and media before processing",async ()=>{
  const {put,get,call,conversions}=multi();
  assert.equal((await call("GET",{Authorization:""},undefined,v2("pack",63))).status,401);
  assert.equal((await get(0)).status,400);
  assert.equal((await get(64)).status,400);
  assert.equal((await get(2)).status,404);
  assert.equal((await put(6)).status,400);
  assert.equal((await call("GET",{},undefined,v2("clip",2))).status,405);
  assert.equal((await call("PUT",{},undefined,v2("pack",3))).status,405);
  assert.equal((await call("PUT",{"Content-Length":"2097153"},undefined,v2("clip",1))).status,413);
  assert.equal((await call("PUT",{"Content-Type":"text/plain"},undefined,v2("clip",1))).status,415);
  assert.equal(conversions(),0);
});

test("an outfit can acquire poses before idle without another conversion",async()=>{
  const {put,get,conversions}=multi();
  for (let i=1;i<6;i++) await put(i);
  assert.ok(validPack(await (await get(62)).arrayBuffer(),key,62));
  assert.deepEqual([...new Uint8Array(await (await get(63)).arrayBuffer())],[1]);
  await put(0);
  assert.ok(validPack(await (await get(63)).arrayBuffer(),key,63));
  assert.equal(conversions(),6);
});
