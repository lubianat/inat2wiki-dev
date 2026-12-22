import { describe, expect, it } from "vitest";
import { restoreRouteFromRedirect, spaRedirectPage } from "../src/lib/deepLinks.js";

/** Run the inline script of 404.html for a URL; return where it redirects (or null). */
function redirectFor(url, base = "/inat2wiki-dev/") {
  const html = spaRedirectPage(base);
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const parsed = new URL(url);
  let target = null;
  const location = {
    pathname: parsed.pathname,
    search: parsed.search,
    hash: parsed.hash,
    replace: (to) => (target = to)
  };
  new Function("window", script)({ location });
  return target;
}

function restore(url, baseUrl) {
  const parsed = new URL(url);
  let replaced = null;
  const win = {
    location: { search: parsed.search, hash: parsed.hash },
    history: { replaceState: (_s, _t, to) => (replaced = to) }
  };
  const result = restoreRouteFromRedirect(win, baseUrl);
  return { result, replaced };
}

describe("404.html redirect", () => {
  it("sends main-app deep links to the main app", () => {
    expect(redirectFor("https://x.github.io/inat2wiki-dev/parse/123?campaign=a#top")).toBe(
      "/inat2wiki-dev/?__route=%2Fparse%2F123%3Fcampaign%3Da#top"
    );
  });

  it("sends preview deep links to that preview", () => {
    expect(redirectFor("https://x.github.io/inat2wiki-dev/pr-preview/pr-12/parse/123")).toBe(
      "/inat2wiki-dev/pr-preview/pr-12/?__route=%2Fparse%2F123"
    );
  });

  it("does not loop when the target app is missing", () => {
    expect(redirectFor("https://x.github.io/inat2wiki-dev/pr-preview/pr-9/?__route=%2F")).toBeNull();
    expect(redirectFor("https://x.github.io/other-repo/page")).toBeNull();
  });
});

describe("restoreRouteFromRedirect", () => {
  it("restores the original route under the app's base", () => {
    const { result, replaced } = restore(
      "https://x/inat2wiki-dev/pr-preview/pr-12/?__route=%2Fparse%2F123%3Fcampaign%3Da#top",
      "/inat2wiki-dev/pr-preview/pr-12/"
    );
    expect(result).toBe(true);
    expect(replaced).toBe("/inat2wiki-dev/pr-preview/pr-12/parse/123?campaign=a#top");
  });

  it.each(["https://x/?a=1", "https://x/?__route=parse", "https://x/?__route=%2F%2Fevil.example"])(
    "ignores %s",
    (url) => {
      expect(restore(url, "/").result).toBe(false);
    }
  );
});
