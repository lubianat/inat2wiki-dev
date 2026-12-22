// Deep links on GitHub Pages.
//
// Pages has no SPA fallback: a request for /<repo>/parse/123 gets the site's
// root 404.html. That page (spaRedirectPage) sends the browser to the right
// app root (the main app, or a PR preview under pr-preview/pr-N/) with the
// original route in ?__route=. On start-up, restoreRouteFromRedirect() puts
// the original URL back before the router reads it.

export const ROUTE_PARAM = "__route";

/** HTML for 404.html; `base` is the main app's base path, e.g. "/inat2wiki-dev/". */
export function spaRedirectPage(base) {
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>iNat2Wiki</title>
    <script>
      (function () {
        var base = ${JSON.stringify(base)};
        var loc = window.location;
        // Already redirected once and still not found: stop instead of looping.
        if (loc.search.indexOf("${ROUTE_PARAM}=") !== -1 || loc.pathname.indexOf(base) !== 0) {
          return;
        }
        var root = base;
        var preview = loc.pathname.slice(base.length).match(/^pr-preview\\/pr-\\d+\\//);
        if (preview) {
          root = base + preview[0];
        }
        var route = "/" + loc.pathname.slice(root.length) + loc.search;
        loc.replace(root + "?${ROUTE_PARAM}=" + encodeURIComponent(route) + loc.hash);
      })();
    </script>
  </head>
  <body>
    <p>Page not found. <a href="${base}">Go to iNat2Wiki</a>.</p>
  </body>
</html>
`;
}

/** Undo the 404.html redirect: turn ?__route=/parse/123 back into <base>/parse/123. */
export function restoreRouteFromRedirect(win = window, baseUrl = import.meta.env.BASE_URL) {
  const params = new URLSearchParams(win.location.search);
  const route = params.get(ROUTE_PARAM);
  if (!route || !route.startsWith("/") || route.startsWith("//")) {
    return false;
  }
  const base = baseUrl.replace(/\/$/, "");
  win.history.replaceState(null, "", `${base}${route}${win.location.hash}`);
  return true;
}
