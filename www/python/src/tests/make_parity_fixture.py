"""Generate tests/fixtures/commons_parity.json.

The Svelte app re-implements commons.py in JavaScript
(svelte-inat2commons/src/lib/commons.js). This fixture records what the Python
code returns for a set of tricky inputs; both test suites check against it, so
the two versions cannot drift apart silently.

Regenerate after changing commons.py (and update commons.js to match):

    python www/python/src/tests/make_parity_fixture.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import commons  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "commons_parity.json")

OPEN_OBSERVATION = {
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

with open(
    os.path.join(os.path.dirname(__file__), "fixtures", "obscured_observation.json"),
    encoding="utf-8",
) as f:
    OBSCURED_OBSERVATION = json.load(f)

UPLOAD_CASES = [
    {
        "name": "open location, cc0, query string in photo url",
        "observation": OPEN_OBSERVATION,
        "photo": {
            "id": 9,
            "license_code": "cc0",
            "url": "https://x/photos/9/square.jpeg?123",
        },
        "extra_categories": [],
    },
    {
        "name": "obscured fixture",
        "observation": OBSCURED_OBSERVATION,
        "photo": OBSCURED_OBSERVATION["photos"][0],
        "extra_categories": ["Wikiconcurso iNaturalist 2026"],
    },
    {
        "name": "unsupported license",
        "observation": OBSCURED_OBSERVATION,
        "photo": OBSCURED_OBSERVATION["photos"][1],
        "extra_categories": [],
    },
    {
        "name": "minimal observation",
        "observation": {"id": 5},
        "photo": {"id": 6, "license_code": "cc-by-sa"},
        "extra_categories": [],
    },
    {
        "name": "taxon geoprivacy hides location, png",
        "observation": {**OPEN_OBSERVATION, "taxon_geoprivacy": "obscured"},
        "photo": {
            "id": 9,
            "license_code": "cc-by",
            "url": "https://x/photos/9/medium.PNG",
        },
        "extra_categories": [],
    },
    {
        "name": "wiki markup in user-supplied text",
        "observation": {
            **OPEN_OBSERVATION,
            "place_guess": "A | B }}[[Category:Spam]]\n{{Delete}} <b>",
            "user": {"id": 2, "name": "Ann | x]]"},
        },
        "photo": {
            "id": 9,
            "license_code": "cc-by",
            "url": "https://x/photos/9/square.jpg",
        },
        "extra_categories": [
            "[[Category:WikiConcurso_2026]]",
            "Tabebuia rosea",
            "  ",
            ":Category:Foo|sort",
            "Bad]]{{x}}",
        ],
    },
    {
        "name": "forbidden file name characters, user without name",
        "observation": {
            **OPEN_OBSERVATION,
            "taxon": None,
            "user": {"id": 3, "name": "", "login_exact": "A/B [x]#1"},
        },
        "photo": {"id": 10, "license_code": "cc-by", "url": None},
        "extra_categories": [],
    },
]

STRING_CASES = {
    "extract_observation_id": [
        "123",
        " #123 ",
        "https://www.inaturalist.org/observations/123",
        "https://www.inaturalist.org/observations/123?foo=bar",
        "https://inaturalist.nz/observations/123/",
        "inaturalist.ca/observations/123#activity",
        "https://www.inaturalist.org/observations/12345678-1234-4abc-9def-0123456789ab",
        "https://www.inaturalist.org/photos/123",
        "abc",
        "",
    ],
    "clean_category": [
        "Category:Foo bar",
        "[[Categoria:Foo_bar]]",
        "[[:Category:Foo|sort]]",
        ":CATEGORÍA: Foo",
        "]]Foo[[",
        "  Foo  ",
        "A{b}c<d>#e",
        "",
    ],
    "escape_wikitext": [
        "plain",
        "a | b",
        "[[x]] {{y}} <z>",
        "  many\n\twhite   space ",
        "",
    ],
    "photo_extension": [
        "https://x/photos/1/square.jpg",
        "https://x/photos/1/square.JPG?1",
        "https://x/photos/1/square.png",
        "https://x/photos/1/square",
        "",
    ],
    "original_photo_url": [
        "https://x/photos/1/square.jpg",
        "https://x/photos/1/medium.jpeg?123",
        "https://x/photos/1/large",
        "https://x/square/photos/1/thumb.png",
        "",
    ],
}

CAMPAIGN_CASES = [
    {
        "a": {"name": "A", "category": "[[Category:Cat_A]]"},
        "b": {"name": "B", "category": "Cat B", "active": False},
        "c": {"name": "no category"},
        "d": {"category": "Only category", "url": "https://example.org"},
        "e": {"category": "Null active", "active": None},
    },
    ["not", "a", "mapping"],
    None,
]


def build():
    return {
        "upload": [
            {
                **case,
                "expected": commons.get_upload_params(
                    case["observation"], case["photo"], case["extra_categories"]
                ),
            }
            for case in UPLOAD_CASES
        ],
        "location_is_public": [
            {"observation": obs, "expected": commons.location_is_public(obs)}
            for obs in [
                OPEN_OBSERVATION,
                OBSCURED_OBSERVATION,
                {**OPEN_OBSERVATION, "geoprivacy": "private"},
                {**OPEN_OBSERVATION, "taxon_geoprivacy": "obscured"},
                {},
            ]
        ],
        "strings": {
            function: [
                {"input": value, "expected": getattr(commons, function)(value)}
                for value in values
            ]
            for function, values in STRING_CASES.items()
        },
        "campaigns": [
            {"input": data, "expected": commons.normalize_campaigns(data)}
            for data in CAMPAIGN_CASES
        ],
    }


if __name__ == "__main__":
    with open(FIXTURE, "w", encoding="utf-8") as f:
        json.dump(build(), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {FIXTURE}")
