// Checks src/lib/commons.js against outputs recorded from the Python code
// (www/python/src/tests/make_parity_fixture.py), so both apps build the same
// Commons upload pages.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import * as commons from "../src/lib/commons.js";

const fixture = JSON.parse(
  readFileSync(
    new URL("../../www/python/src/tests/fixtures/commons_parity.json", import.meta.url),
    "utf-8"
  )
);

const JS_NAMES = {
  extract_observation_id: "extractObservationId",
  clean_category: "cleanCategory",
  escape_wikitext: "escapeWikitext",
  photo_extension: "photoExtension",
  original_photo_url: "originalPhotoUrl"
};

describe("parity with commons.py", () => {
  for (const [pyName, cases] of Object.entries(fixture.strings)) {
    it.each(cases)(`${pyName}(%j)`, ({ input, expected }) => {
      expect(commons[JS_NAMES[pyName]](input)).toEqual(expected);
    });
  }

  it.each(fixture.upload)("upload params: $name", ({ observation, photo, extra_categories, expected }) => {
    expect(commons.getUploadParams(observation, photo, extra_categories)).toEqual(expected);
  });

  it.each(fixture.location_is_public)("locationIsPublic #%#", ({ observation, expected }) => {
    expect(commons.locationIsPublic(observation)).toBe(expected);
  });

  it.each(fixture.campaigns)("normalizeCampaigns #%#", ({ input, expected }) => {
    expect(commons.normalizeCampaigns(input)).toEqual(expected);
  });
});
