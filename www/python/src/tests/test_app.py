import json
import os
import urllib.parse

import pytest
import requests

import app as myapp
from app import app

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def load_fixture(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


def decoded(html):
    return urllib.parse.unquote(html.replace("&amp;", "&"))


@pytest.fixture
def client():
    app.testing = True
    return app.test_client()


def test_index(client):
    response = client.get("/")
    assert response.status_code == 200


def test_parse_obs_supported(monkeypatch, client):
    # Prepare dummy observation data with a supported license
    dummy_obs = {
        "id": 42,
        "taxon": {"min_species_taxon_id": 42, "name": "TestTaxon"},
        "photos": [
            {
                "url": "https://static.inaturalist.org/photos/7/square.jpg",
                "license_code": "cc-by",
            }
        ],
    }
    # Monkey-patch external dependencies
    monkeypatch.setattr(myapp, "request_observation_data", lambda oid: dummy_obs)
    monkeypatch.setattr(myapp, "lookup_id", lambda taxon_id, prop, default="": "Q42")
    monkeypatch.setattr(
        myapp, "get_commons_url", lambda obs, photo, cats: "http://upload"
    )

    # Call the parse_obs route
    response = client.get("/parse/42")
    assert response.status_code == 200
    html = response.data.decode("utf-8")
    # Should show modified URL and upload button
    assert "/photos/7/original.jpg" in html
    assert '<a href="http://upload"' in html
    assert "License: cc-by" in html
    # QID and taxon name should appear
    assert "Q42" in html
    assert "TestTaxon" in html


def test_parse_obs_unsupported(monkeypatch, client):
    # Prepare dummy observation data with an unsupported license
    dummy_obs = {
        "id": 99,
        "taxon": {"min_species_taxon_id": 99, "name": "OtherTaxon"},
        "photos": [
            {"url": "http://example.com/img_square.jpg", "license_code": "cc-by-nc"}
        ],
    }
    # Monkey-patch external dependencies
    monkeypatch.setattr(myapp, "request_observation_data", lambda oid: dummy_obs)
    monkeypatch.setattr(myapp, "lookup_id", lambda taxon_id, prop, default="": "")

    # Call the parse_obs route
    response = client.get("/parse/99")
    assert response.status_code == 200
    html = response.data.decode("utf-8")
    # Should show placeholder text for unsupported license
    assert "License not supported" in html
    # No upload button should be rendered
    assert '<a href="http://upload"' not in html
    # Taxon name and observation id should appear
    assert "Observation 99" in html
    assert "OtherTaxon" in html


def test_parse_obs_missing_geojson(monkeypatch, client):
    """
    Observation 279 666 022 has 'geojson': null and currently crashes.
    The view should render a page and fall back gracefully.
    """
    dummy_obs = {
        "id": 279666022,
        "taxon": {"min_species_taxon_id": 999, "name": "GeojsonlessTaxon"},
        "geojson": None,  # <-- culprit
        "photos": [
            {
                "url": "http://example.com/img_square.jpg",
                "license_code": "cc-by",
                "id": 1234,
            }
        ],
        "user": {
            "id": 5678,
            "login": "TestUser",
            "name": "Test User",
        },
        "place_guess": "Test Place",
        "observed_on": "2023-01-01",
    }

    # stub network / helpers
    monkeypatch.setattr(myapp, "request_observation_data", lambda oid: dummy_obs)
    monkeypatch.setattr(myapp, "lookup_id", lambda tid, prop, default="": "")

    resp = client.get("/parse/279666022")
    assert resp.status_code == 200


def test_parse_obs_obscured_fixture(monkeypatch, client):
    """Issue #4: obscured observations used to crash with a 500 error."""
    monkeypatch.setattr(
        myapp,
        "request_observation_data",
        lambda oid: load_fixture("obscured_observation.json"),
    )
    monkeypatch.setattr(myapp, "lookup_id", lambda tid, prop, default="": "Q1")

    resp = client.get("/parse/279666022")
    assert resp.status_code == 200
    html = decoded(resp.data.decode("utf-8"))
    assert "Special:Upload" in html
    assert "{{Location" not in html  # never leak obscured coordinates
    assert "obscured or private" in html
    assert "SomeUser" in html  # falls back to login_exact
    assert "/photos/1111/original.jpg" in html


def test_parse_obs_not_found(monkeypatch, client):
    def missing(oid):
        raise myapp.ObservationNotFound(oid)

    monkeypatch.setattr(myapp, "request_observation_data", missing)
    resp = client.get("/parse/1")
    assert resp.status_code == 404
    assert "was not found on iNaturalist" in resp.data.decode("utf-8")


def test_parse_obs_inat_down(monkeypatch, client):
    def down(oid):
        raise requests.ConnectionError("boom")

    monkeypatch.setattr(myapp, "request_observation_data", down)
    resp = client.get("/parse/1")
    assert resp.status_code == 502
    assert "Could not reach iNaturalist" in resp.data.decode("utf-8")


def test_parse_obs_wikidata_down(monkeypatch, client):
    def broken(*args, **kwargs):
        raise RuntimeError("SPARQL timeout")

    monkeypatch.setattr(
        myapp,
        "request_observation_data",
        lambda oid: load_fixture("obscured_observation.json"),
    )
    monkeypatch.setattr(myapp, "lookup_id", broken)
    resp = client.get("/parse/279666022")
    assert resp.status_code == 200
    assert "not found" in resp.data.decode("utf-8")


@pytest.mark.parametrize(
    "raw",
    [
        "279666022",
        " 279666022 ",
        "https://www.inaturalist.org/observations/279666022",
        "https://inaturalist.nz/observations/279666022",
        "inaturalist.ca/observations/279666022?locale=fr",
        "https://www.inaturalist.org/observations/279666022/",
    ],
)
def test_parse_form_accepts_ids_and_urls(client, raw):
    """Issue #8: paste a full observation URL from any iNat network site."""
    resp = client.post("/parse", data={"obs_id": raw})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/parse/279666022")


def test_parse_form_keeps_campaign(client):
    resp = client.post(
        "/parse",
        data={
            "obs_id": "42",
            "campaign": "wikiconcurso-inaturalist-2026",
            "category": "Flora",
        },
    )
    assert resp.status_code == 302
    location = resp.headers["Location"]
    assert "/parse/42" in location
    assert "campaign=wikiconcurso-inaturalist-2026" in location
    assert "category=Flora" in location


def test_parse_form_rejects_garbage(client):
    resp = client.post("/parse", data={"obs_id": "not an observation"})
    assert resp.status_code == 200
    assert "Could not find an observation id" in resp.data.decode("utf-8")


def test_parse_with_campaign_and_category(monkeypatch, client):
    """Issue #6: upload straight into a campaign category."""
    monkeypatch.setattr(
        myapp,
        "request_observation_data",
        lambda oid: load_fixture("obscured_observation.json"),
    )
    monkeypatch.setattr(myapp, "lookup_id", lambda tid, prop, default="": "")
    resp = client.get(
        "/parse/279666022?campaign=wikiconcurso-inaturalist-2026&category=Category:Flora+of+Wellington"
    )
    html = decoded(resp.data.decode("utf-8"))
    assert "[[Category:Wikiconcurso iNaturalist 2026]]" in html
    assert "[[Category:Flora of Wellington]]" in html


def test_unknown_campaign_is_ignored(monkeypatch, client):
    monkeypatch.setattr(
        myapp,
        "request_observation_data",
        lambda oid: load_fixture("obscured_observation.json"),
    )
    monkeypatch.setattr(myapp, "lookup_id", lambda tid, prop, default="": "")
    resp = client.get("/parse/279666022?campaign=nope")
    assert resp.status_code == 200
    assert "Wikiconcurso iNaturalist 2026]]" not in decoded(resp.data.decode("utf-8"))


def test_load_campaigns(tmp_path):
    campaigns_file = tmp_path / "campaigns.yaml"
    campaigns_file.write_text(
        "a:\n  name: A\n  category: '[[Category:Cat_A]]'\n"
        "b:\n  name: B\n  category: Cat B\n  active: false\n"
        "c:\n  name: no category\n"
    )
    assert myapp.load_campaigns(str(campaigns_file)) == {
        "a": {"name": "A", "category": "Cat A", "url": None}
    }
    assert myapp.load_campaigns(str(tmp_path / "missing.yaml")) == {}


def test_default_campaigns_file_is_valid():
    campaigns = myapp.load_campaigns()
    assert campaigns
    assert all(c["category"] for c in campaigns.values())


def test_gallery_link(client):
    """Issue #7: link to every image uploaded with inat2wiki."""
    html = client.get("/").data.decode("utf-8")
    assert myapp.UPLOADED_GALLERY_URL in html


def test_about(client):
    assert client.get("/about").status_code == 200


def test_redirect_only_forwards_known_options(client):
    """Review finding: arbitrary query keys reached url_for (500 on observation_id)."""
    resp = client.get("/parse/%20123?observation_id=5&_external=1&campaign=x")
    assert resp.status_code == 302
    assert resp.headers["Location"] == "/parse/123?campaign=x"


def test_form_error_keeps_choices(client):
    resp = client.post(
        "/parse",
        data={
            "obs_id": "nope",
            "campaign": "wikiconcurso-inaturalist-2026",
            "category": "Flora",
        },
    )
    html = resp.data.decode("utf-8")
    assert 'value="wikiconcurso-inaturalist-2026" selected' in html
    assert 'value="Flora"' in html


def test_taxon_geoprivacy_shows_notice(monkeypatch, client):
    obs = load_fixture("obscured_observation.json")
    obs.update(obscured=False, geoprivacy=None, taxon_geoprivacy="obscured")
    monkeypatch.setattr(myapp, "request_observation_data", lambda oid: obs)
    monkeypatch.setattr(myapp, "lookup_id", lambda tid, prop, default="": "")
    html = decoded(client.get("/parse/279666022").data.decode("utf-8"))
    assert "obscured or private" in html
    assert "{{Location" not in html


def test_campaigns_file_must_be_mapping(tmp_path):
    campaigns_file = tmp_path / "campaigns.yaml"
    campaigns_file.write_text("- a\n- b\n")
    assert myapp.load_campaigns(str(campaigns_file)) == {}
