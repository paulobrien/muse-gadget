// Run against the actual Wrangler bundle. No real account or conversion needed.
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { createHash, randomBytes } from "node:crypto";
import assert from "node:assert/strict";

const random=()=>randomBytes(32).toString("hex");
const admin=random(), owner=random(), guest=random();
const runtime=new Miniflare(convertV4MiniflareOptions({
  cf:false,
  modules:true,scriptPath:".wrangler/invite-test/index.js",compatibilityDate:"2026-06-01",
  bindings:{ADMIN_KEY:admin,DEVICE_KEY:owner},
  durableObjects:{ACCESS:{className:"InviteRegistry",useSQLite:true}},r2Buckets:["PACKS"]
}));
const api=(path,key,method="POST",body)=>runtime.dispatchFetch("https://example.test"+path,{
  method,headers:{Authorization:"Bearer "+key,"Content-Type":"text/plain"},body
});
try {
  const route="/v1/invites";
  const made=await api(route,admin);
  assert.equal(made.status,201);
  const {secret,id}=await made.json();
  const digest=createHash("sha256").update(guest).digest("hex");
  assert.equal((await api(route+"/redeem",secret,"POST",digest)).status,204);
  assert.equal((await api(route+"/redeem",secret,"POST",random())).status,403);
  const pack="/v2/pack/"+random()+"/1";
  assert.equal((await api(pack,guest,"GET")).status,404);
  const [entry]=await (await api(route,admin,"GET")).json();
  assert.equal(entry.requests,1);
  assert.equal((await api(route+"/"+id+"/revoke",admin)).status,204);
  assert.equal((await api(pack,guest,"GET")).status,401);
  assert.equal((await api(pack,owner,"GET")).status,404);
  console.log("Cloudflare runtime with SQLite and R2 passed.");
} finally {
  await runtime.dispose();
}
