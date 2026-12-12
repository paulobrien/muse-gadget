import test from "node:test";
import assert from "node:assert/strict";
import { crc32 } from "node:zlib";
import { handle, validPack } from "../worker/service.js";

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
  function call(method, options={}, convert=() => new Response(makePack())) {
    const headers = {Authorization:"Bearer " + token, "Content-Length":String(clip.length),
      "Content-Type":"video/mp4", ...options};
    const req = new Request(url, {method, headers, body:method === "PUT" ? clip : null});
    return handle(req,env,(source,bytes) => {
      count++;
      assert.equal(source,key);
      assert.deepEqual(Buffer.from(bytes),clip);
      return convert();
    });
  }
  return {call, env, objects, conversions:() => count};
}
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
