import { Container, getContainer } from "@cloudflare/containers";
import { handle } from "./service.js";
import { DurableObject } from "cloudflare:workers";
import { Registry } from "./access.js";

export class InviteRegistry extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.registry=new Registry(ctx.storage);
  }
  issue(hash) { return this.registry.issue(hash); }
  redeem(invite, device) { return this.registry.redeem(invite,device); }
  revoke(id) { return this.registry.revoke(id); }
  list() { return this.registry.list(); }
  reserve(device,action,amount) { return this.registry.reserve(device,action,amount); }
}

export class Converter extends Container {
  defaultPort = 8080;
  sleepAfter = "90s";
  enableInternet = false;
}

export default {
  async fetch(request, env) {
    try {
      return await handle(request, env, (key, bytes, kind) =>
        getContainer(env.ENCODER, "idle").fetch(new Request("http://converter/encode/" + key + (kind === undefined ? "" : "?kind=" + kind), {
          method: "POST", body: bytes, headers: {"Content-Type": "video/mp4"}
        })));
    } catch {
      return new Response(null, {status: 503, headers: {"Retry-After": "60"}});
    }
  }
};
