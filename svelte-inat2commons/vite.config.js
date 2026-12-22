import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { parse as parseYaml } from "yaml";
import { normalizeCampaigns } from "./src/lib/commons.js";
import { spaRedirectPage } from "./src/lib/deepLinks.js";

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

/** Emits 404.html, which sends deep links on GitHub Pages back into the app. */
function spaRedirectPlugin(base) {
  return {
    name: "inat2wiki-spa-redirect",
    apply: "build",
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "404.html", source: spaRedirectPage(base) });
    }
  };
}

// GitHub Pages serves the app from /<repo>/ (or /<repo>/pr-preview/pr-N/ for a
// PR preview); the workflows set BASE_PATH. 404.html must always point at the
// main app's base, which is where Pages looks for it (MAIN_BASE_PATH).
const base = process.env.BASE_PATH || "/";
const mainBase = process.env.MAIN_BASE_PATH || base;

export default defineConfig({
  base,
  plugins: [svelte(), campaignsPlugin(), spaRedirectPlugin(mainBase)],
  server: {
    port: 5173
  },
  test: {
    include: ["test/**/*.test.js"]
  }
});
