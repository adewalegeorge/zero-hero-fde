// The Cloudflare Worker for the hosted dashboard. See docs/HOSTING.md.
import { handle } from "./api.mjs";

export default {
  fetch(request, env) {
    return handle(request, env);
  },
};
