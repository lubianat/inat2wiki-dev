import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { parse as parseYaml } from "yaml";
import { normalizeCampaigns } from "./src/lib/commons.js";

// The Flask and Svelte apps share one list of campaigns.
const CAMPAIGNS_FILE = fileURLToPath(
  new URL("../www/python/src/campaigns.yaml", import.meta.url)
);

/** Exposes campaigns.yaml as `import campaigns from "virtual:campaigns"`. */
function campaignsPlugin() {
  const id = "virtual:campaigns";
  const resolvedId = "\0" + id;
  return {
    name: "inat2wiki-campaigns",
    resolveId(source) {
      return source === id ? resolvedId : null;
    },
    load(loadId) {
      if (loadId !== resolvedId) {
        return null;
      }
      this.addWatchFile(CAMPAIGNS_FILE);
      const campaigns = normalizeCampaigns(parseYaml(readFileSync(CAMPAIGNS_FILE, "utf-8")));
      return `export default ${JSON.stringify(campaigns)};`;
    }
  };
}

export default defineConfig({
  // GitHub Pages serves the app from /<repo>/; the deploy workflow sets BASE_PATH.
  base: process.env.BASE_PATH || "/",
  plugins: [svelte(), campaignsPlugin()],
  server: {
    port: 5173
  },
  test: {
    include: ["test/**/*.test.js"]
  }
});
