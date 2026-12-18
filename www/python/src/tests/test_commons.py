import json
import os
import re
import urllib.parse

import pytest

import commons

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


@pytest.fixture
def obscured():
    with open(
        os.path.join(FIXTURES, "obscured_observation.json"), encoding="utf-8"
    ) as f:
        return json.load(f)


def upload_params(url):
    query = urllib.parse.urlparse(url).query
    return {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}


def open_observation():
    return {
        "id": 1,
        "obscured": False,
        "geoprivacy": None,
        "taxon_geoprivacy": "open",
        "geojson": {"coordinates": [-46.6, -23.5]},
        "place_guess": "São Paulo",
        "observed_on": "2024-05-01",
        "taxon": {"name": "Tabebuia rosea"},
        "user": {"id": 2, "login": "user", "name": "Jane Doe"},
    }


@pytest.mark.parametrize(
    "text,expected",
    [
        ("123", "123"),
        ("#123", "123"),
        ("https://www.inaturalist.org/observations/123", "123"),
        ("https://www.inaturalist.org/observations/123?foo=bar", "123"),
        ("https://inaturalist.nz/observations/123", "123"),
        ("http://www.argentinat.org/observations/123/", "123"),
        ("https://www.inaturalist.org/photos/123", None),
        ("abc", None),
        ("", None),
        (None, None),
    ],
)
def test_extract_observation_id(text, expected):
    assert commons.extract_observation_id(text) == expected


def test_open_location_is_included():
    photo = {
        "id": 9,
        "license_code": "cc0",
        "url": "https://x/photos/9/square.jpeg?123",
    }
    params = upload_params(commons.get_commons_url(open_observation(), photo))
    assert params["wpLicense"] == "Cc-zero"
    assert params["wpDestFile"] == "Tabebuia rosea - Jane Doe - 9.jpeg"
    assert params["wpUploadFileURL"] == "https://x/photos/9/original.jpeg?123"
    text = params["wpUploadDescription"]
    assert "{{Location|-23.5|-46.6|source:iNaturalist}}" in text
    assert "|description=Tabebuia rosea, São Paulo, 2024-05-01 (iNaturalist)." in text
    assert "{{iNaturalist|1}}" in text
    assert "[[Category:Media uploaded with inat2wiki]]" in text
    assert "[[Category:Tabebuia rosea]]" in text


@pytest.mark.parametrize(
    "changes",
    [
        {"obscured": True},
        {"geoprivacy": "private"},
        {"geoprivacy": "obscured"},
        {"taxon_geoprivacy": "obscured"},
        {"geojson": None},
    ],
)
def test_hidden_location_is_not_included(changes):
    observation = {**open_observation(), **changes}
    photo = {"id": 9, "license_code": "cc-by", "url": "https://x/photos/9/square.jpg"}
    text = upload_params(commons.get_commons_url(observation, photo))[
        "wpUploadDescription"
    ]
    assert "{{Location" not in text


def test_obscured_fixture(obscured):
    url = commons.get_commons_url(obscured, obscured["photos"][0])
    params = upload_params(url)
    assert params["wpDestFile"] == "Hebe speciosa - SomeUser - 1111.jpeg"
    assert "{{Location" not in params["wpUploadDescription"]
    assert (
        "|description=Hebe speciosa, Wellington, NZ (iNaturalist)."
        in params["wpUploadDescription"]
    )


def test_unsupported_license(obscured):
    assert commons.get_commons_url(obscured, obscured["photos"][1]) is None
    assert commons.get_commons_url(obscured, {"id": 1, "license_code": None}) is None


def test_minimal_observation_does_not_crash():
    """Missing taxon, user, dates and place should never raise."""
    url = commons.get_commons_url({"id": 5}, {"id": 6, "license_code": "cc-by-sa"})
    params = upload_params(url)
    assert params["wpLicense"] == "cc-by-sa-4.0"
    assert params["wpDestFile"] == "Unidentified - 6.jpeg"
    assert "Unidentified organism (iNaturalist)." in params["wpUploadDescription"]


def test_png_keeps_extension():
    """Upstream inat2wiki#15: parse PNGs as PNGs."""
    photo = {"id": 9, "license_code": "cc-by", "url": "https://x/photos/9/square.PNG"}
    params = upload_params(commons.get_commons_url(open_observation(), photo))
    assert params["wpDestFile"].endswith(".png")
    assert params["wpUploadFileURL"] == "https://x/photos/9/original.PNG"


def test_extra_categories_are_cleaned_and_deduplicated():
    photo = {"id": 9, "license_code": "cc-by", "url": "https://x/photos/9/square.jpg"}
    url = commons.get_commons_url(
        open_observation(),
        photo,
        ["[[Category:WikiConcurso_2026]]", "Tabebuia rosea", "  ", "Bad]]{{x}}|name"],
    )
    text = upload_params(url)["wpUploadDescription"]
    assert text.count("[[Category:Tabebuia rosea]]") == 1
    assert "[[Category:WikiConcurso 2026]]" in text
    assert "[[Category:Badx]]" in text  # "|name" is a sort key, dropped


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Category:Foo bar", "Foo bar"),
        ("[[Categoria:Foo_bar]]", "Foo bar"),
        ("  Foo  ", "Foo"),
        ("", ""),
        (None, ""),
    ],
)
def test_clean_category(raw, expected):
    assert commons.clean_category(raw) == expected


def test_title_strips_forbidden_characters():
    observation = {**open_observation(), "user": {"id": 1, "name": "A/B [x]"}}
    photo = {"id": 9, "license_code": "cc-by", "url": "https://x/photos/9/square.jpg"}
    assert (
        commons.build_upload_title(observation, photo)
        == "Tabebuia rosea - A-B -x- - 9.jpeg"
    )


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise commons.requests.HTTPError(self.status_code)


@pytest.mark.parametrize("status,payload", [(200, {"results": []}), (404, {})])
def test_request_observation_not_found(monkeypatch, status, payload):
    monkeypatch.setattr(
        commons.requests, "get", lambda *a, **k: FakeResponse(status, payload)
    )
    with pytest.raises(commons.ObservationNotFound):
        commons.request_observation_data("1")


def test_request_observation_ok(monkeypatch):
    monkeypatch.setattr(
        commons.requests,
        "get",
        lambda *a, **k: FakeResponse(200, {"results": [{"id": 1}]}),
    )
    assert commons.request_observation_data("1") == {"id": 1}


def test_uuid_links_are_not_misread():
    """Review finding: UUID links used to resolve to their leading digits."""
    uuid_url = (
        "https://www.inaturalist.org/observations/12345678-1234-4abc-9def-0123456789ab"
    )
    assert commons.extract_observation_id(uuid_url) is None
    assert (
        commons.extract_observation_id("https://inaturalist.org/observations/123abc")
        is None
    )


@pytest.mark.parametrize(
    "raw,expected",
    [
        (":Category:Foo", "Foo"),
        ("[[Category:Foo|sort key]]", "Foo"),
        ("[[:Category:Foo_bar]]", "Foo bar"),
    ],
)
def test_clean_category_pasted_forms(raw, expected):
    assert commons.clean_category(raw) == expected


def test_user_supplied_text_cannot_break_wikitext():
    """Review finding: place names / user names were pasted unescaped."""
    observation = {
        **open_observation(),
        "place_guess": "A | B }}[[Category:Spam]]\n{{Delete}}",
        "user": {"id": 2, "name": "Ann | x]]"},
    }
    photo = {"id": 9, "license_code": "cc-by", "url": "https://x/photos/9/square.jpg"}
    text = upload_params(commons.get_commons_url(observation, photo))[
        "wpUploadDescription"
    ]
    assert "[[Category:Spam]]" not in text
    assert "{{Delete}}" not in text
    assert (
        "A {{!}} B &#125;&#125;&#91;&#91;Category:Spam&#93;&#93; &#123;&#123;Delete&#125;&#125;"
        in text
    )
    assert "|author=[https://www.inaturalist.org/users/2 Ann {{!}} x&#93;&#93;]" in text
    # No categories other than the expected ones, and every line of the
    # {{Information}} template is still one of its own parameters.
    assert re.findall(r"\[\[Category:[^\]]*\]\]", text) == [
        "[[Category:Media uploaded with inat2wiki]]",
        "[[Category:Tabebuia rosea]]",
    ]
    information = text[: text.index("\n}}")].splitlines()
    assert information[0] == "{{Information"
    assert all(line.startswith("|") for line in information[1:])


def test_parity_fixture_is_up_to_date():
    """The JS port is tested against this fixture; regenerate it when commons.py changes."""
    from make_parity_fixture import FIXTURE, build

    with open(FIXTURE, encoding="utf-8") as f:
        assert json.load(f) == json.loads(json.dumps(build())), (
            "Run: python www/python/src/tests/make_parity_fixture.py "
            "(and update svelte-inat2commons/src/lib/commons.js to match)"
        )
