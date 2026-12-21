// One small SQLite Durable Object serializes invite redemption and reservations.
// Only hashes cross the RPC boundary. No clip data, Muse IDs or signed URLs.
const day = 86400000;
export const limits = {requests:240, conversions:24, dailyBytes:8*1048576, monthlyBytes:64*1048576};
const hex = bytes => Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2,"0")).join("");
export async function fingerprint(value) {
  return hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value)));
}

export class Registry {
  constructor(storage) {
    this.storage=storage;
    this.sql=storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS guests (
      id TEXT PRIMARY KEY, invite TEXT UNIQUE, expires INTEGER, device TEXT UNIQUE,
      activated INTEGER, revoked INTEGER)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS usage (
      id TEXT, day INTEGER, requests INTEGER DEFAULT 0, conversions INTEGER DEFAULT 0,
      bytes INTEGER DEFAULT 0, PRIMARY KEY (id, day))`);
  }
  issue(hash, now=Date.now()) {
    const id=hash.slice(0,20), expires=now+7*day;
    this.sql.exec("INSERT INTO guests(id,invite,expires) VALUES(?,?,?)",id,hash,expires);
    return {id,expires};
  }
  redeem(invite,device,now=Date.now()) {
    // A retry from the same tab can finish an interrupted USB setup. A second
    // device can never replace the original key, even with the original code.
    return this.sql.exec(`UPDATE guests SET device=?, activated=coalesce(activated,?)
      WHERE invite=? AND expires>? AND revoked IS NULL AND (device IS NULL OR device=?)
      RETURNING id`,device,now,invite,now,device).toArray().length===1;
  }
  revoke(id,now=Date.now()) {
    return this.sql.exec("UPDATE guests SET revoked=? WHERE id=? AND revoked IS NULL RETURNING id",
      now,id).toArray().length===1;
  }
  list(now=Date.now()) {
    return this.sql.exec(`SELECT g.id,expires,activated,revoked,coalesce(requests,0) AS requests,
      coalesce(conversions,0) AS conversions,coalesce(bytes,0) AS bytes FROM guests g
      LEFT JOIN usage u ON u.id=g.id AND u.day=? ORDER BY expires DESC`,Math.floor(now/day)).toArray();
  }
  reserve(device,action,amount=1,now=Date.now()) {
    return this.storage.transactionSync(() => {
      const d=Math.floor(now/day);
      const [guest]=this.sql.exec("SELECT id FROM guests WHERE device=? AND revoked IS NULL",device).toArray();
      if (!guest) return {status:401};
      const id=guest.id;
      if (!Object.hasOwn(limits,action) || !["requests","conversions","dailyBytes"].includes(action) ||
          !Number.isSafeInteger(amount) || amount<=0) throw Error("Invalid reservation");
      const field=action==="dailyBytes" ? "bytes" : action;
      const [row]=this.sql.exec("SELECT * FROM usage WHERE id=? AND day=?",id,d).toArray();
      if ((row?.[field] ?? 0)+amount>limits[action]) return {status:429};
      if (field==="bytes") {
        const [sum]=this.sql.exec("SELECT coalesce(sum(bytes),0) AS total FROM usage WHERE id=? AND day>=?",id,d-30).toArray();
        if (sum.total+amount>limits.monthlyBytes) return {status:429};
      }
      if (!row) {
        this.sql.exec("DELETE FROM usage WHERE day<?",d-30);
        this.sql.exec("INSERT INTO usage(id,day) VALUES(?,?)",id,d);
      }
      this.sql.exec(`UPDATE usage SET ${field}=${field}+? WHERE id=? AND day=?`,amount,id,d);
      return {status:200,id};
    });
  }
}

const headers={"Cache-Control":"no-store"};
const cors={...headers,"Access-Control-Allow-Origin":"*", "Access-Control-Allow-Methods":"POST",
  "Access-Control-Allow-Headers":"Authorization, Content-Type","Access-Control-Max-Age":"600"};
export async function management(request,env,path,authorized) {
  const redeem=path==="/v1/invites/redeem";
  const reply=status=>new Response(null,{status,headers:redeem?cors:headers});
  if (!env.ACCESS || !/^[a-f0-9]{64}$/.test(env.ADMIN_KEY||"") || env.ADMIN_KEY===env.DEVICE_KEY) return reply(404);
  if (redeem && request.method==="OPTIONS") return reply(204);
  const auth=request.headers.get("Authorization");
  if (!redeem && !await authorized(auth,env.ADMIN_KEY)) return reply(401);
  const access=env.ACCESS.getByName("registry");
  if (!redeem && path==="/v1/invites" && request.method==="GET")
    return Response.json(await access.list(),{headers});
  if (request.method!=="POST") return reply(405);
  if (redeem) {
    if (!/^Bearer [a-f0-9]{48}$/.test(auth||"") || request.headers.get("Content-Length")!=="64") return reply(400);
    const device=await request.text();
    if (!/^[a-f0-9]{64}$/.test(device)) return reply(400);
    return reply(await access.redeem(await fingerprint(auth.slice(7)),device) ? 204 : 403);
  }
  if (path==="/v1/invites") {
    const secret=hex(crypto.getRandomValues(new Uint8Array(24)));
    const info=await access.issue(await fingerprint(secret));
    return Response.json({...info,secret},{headers,status:201});
  }
  const match=/^\/v1\/invites\/([a-f0-9]{20})\/revoke$/.exec(path);
  if (match) return reply(await access.revoke(match[1])?204:404);
  return reply(404);
}
