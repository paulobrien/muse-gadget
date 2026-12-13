import { Container, getContainer } from "@cloudflare/containers";
import { handle } from "./service.js";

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
