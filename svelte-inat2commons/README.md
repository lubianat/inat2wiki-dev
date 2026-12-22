# iNat2Wiki (Svelte)

Static Svelte app that mirrors both Flask apps in this repo:

- **inat2wiki-dev**: Home, Parse observation, language switcher, and Commons upload links
- **inat2wiki (legacy)**: User list, Project list, Wikistub, About

The data flow matches the legacy Python module behavior by using iNaturalist
and Wikidata endpoints directly in the browser.

## Development

From the repo root:

```bash
cd svelte-inat2commons
npm install
npm run dev
```

Build static assets:

```bash
npm run build
```

Run the tests:

```bash
npm test
```

## Keeping it in sync with the Flask app

- **Upload links:** `src/lib/commons.js` is a port of `www/python/src/commons.py`.
  `test/parity.test.js` checks it against outputs recorded from the Python code in
  `www/python/src/tests/fixtures/commons_parity.json`. After changing `commons.py`,
  regenerate that file with `python www/python/src/tests/make_parity_fixture.py`
  and update `commons.js` until `npm test` passes again. CI runs both test suites.
- **Campaigns:** read at build time from `www/python/src/campaigns.yaml`, the same
  file the Flask app uses (exposed as `import campaigns from "virtual:campaigns"`).
- **Translations:** the strings for the parse page match the Flask `.po` catalogs.

## Deployment

The app is published on GitHub Pages from the `gh-pages` branch:

- `https://<owner>.github.io/<repo>/`: the `main` branch, deployed by
  `.github/workflows/deploy-svelte.yml` on every push that touches the app (or from
  the Actions tab, "Run workflow").
- `https://<owner>.github.io/<repo>/pr-preview/pr-<N>/`: a preview of each pull
  request, deployed by `.github/workflows/preview-svelte.yml`. A bot comment on the
  PR links to it, and the preview is removed when the PR is closed. PRs from forks
  get no preview.

One-time setup: in the repository settings, under **Pages**, set **Source** to
**Deploy from a branch**, branch **gh-pages**, folder **/ (root)**. The branch is
created by the first deploy.

Deep links such as `/parse/123` work through `404.html` (generated at build time,
see `src/lib/deepLinks.js`). It redirects to the right app root, main or preview,
which then restores the original URL. Builds take the sub-path from `BASE_PATH`.
For example, `BASE_PATH=/inat2wiki-dev/ npm run build`.
