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

`.github/workflows/deploy-svelte.yml` builds the app and publishes it to GitHub Pages
on every push to `main` that touches the app (or from the Actions tab, "Run workflow").
Pages serves it at `https://<owner>.github.io/<repo>/`, so the build sets `BASE_PATH`
and the router strips it. Deep links such as `/parse/123` work through a copy of
`index.html` saved as `404.html`.

One-time setup: in the repository settings, under **Pages**, set **Source** to
**GitHub Actions**.

To build locally for a sub-path: `BASE_PATH=/inat2wiki-dev/ npm run build`.

## Routes

- `/` – new home page
- `/parse` and `/parse/:observationId` – parse observation
- `/userlist` and `/userlist/:username` – legacy user list
- `/projectlist` and `/projectlist/:projectSlug` – legacy project list
- `/wikistub/:lang` and `/wikistub/:lang/:qidOrName` – legacy Wikipedia stub
- `/about` – legacy about page
