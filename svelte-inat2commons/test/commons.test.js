import { describe, expect, it } from "vitest";
import campaigns from "virtual:campaigns";
import {
  ObservationNotFound,
  getCommonsUrl,
  requestObservationData
} from "../src/lib/commons.js";

const fakeFetch = (status, payload) => async () => ({
  status,
  ok: status >= 200 && status < 300,
  json: async () => payload
});

describe("requestObservationData", () => {
  it("returns the first result", async () => {
    await expect(requestObservationData("1", fakeFetch(200, { results: [{ id: 1 }] }))).resolves.toEqual({ id: 1 });
  });

  it.each([
    [404, {}],
    [200, { results: [] }]
  ])("raises ObservationNotFound on %i", async (status, payload) => {
    await expect(requestObservationData("1", fakeFetch(status, payload))).rejects.toBeInstanceOf(ObservationNotFound);
  });

  it("raises a plain error when iNaturalist fails", async () => {
    const error = await requestObservationData("1", fakeFetch(503, {})).catch((e) => e);
    expect(error).toBeInstanceOf(Error);
    expect(error).not.toBeInstanceOf(ObservationNotFound);
  });
});

describe("getCommonsUrl", () => {
  it("encodes every parameter so the link round-trips", () => {
    const observation = { id: 1, taxon: { name: "A b" }, user: { id: 2, name: "C & D" }, place_guess: "x?y=z#w" };
    const url = new URL(getCommonsUrl(observation, { id: 3, license_code: "cc-by", url: "https://x/photos/3/square.jpg" }));
    expect(url.origin + url.pathname).toBe("https://commons.wikimedia.org/wiki/Special:Upload");
    expect(url.searchParams.get("wpLicense")).toBe("cc-by-4.0");
    expect(url.searchParams.get("wpDestFile")).toBe("A b - C & D - 3.jpeg");
    expect(url.searchParams.get("wpUploadDescription")).toContain("x?y=z#w");
    expect(url.hash).toBe("");
  });

  it("returns null for non-free licenses", () => {
    expect(getCommonsUrl({}, { id: 1, license_code: "cc-by-nc" })).toBeNull();
  });
});

describe("campaigns.yaml", () => {
  it("is shared with the Flask app and has valid entries", () => {
    expect(Object.keys(campaigns).length).toBeGreaterThan(0);
    for (const campaign of Object.values(campaigns)) {
      expect(campaign.name).toBeTruthy();
      expect(campaign.category).toBeTruthy();
    }
  });
});
