"""Helpers to turn iNaturalist observation data into Wikimedia Commons upload links.

This is a defensive re-implementation of ``inat2wiki.parse_observation.get_commons_url``:
iNaturalist responses frequently omit or null out fields (obscured or private
locations, unidentified taxa, users without a display name...), and every one of
those used to surface as a 500 error. Everything here tolerates missing data.
"""

import re
import textwrap
import urllib.parse

import requests

INAT_API_URL = "https://api.inaturalist.org/v1/observations/{observation_id}"
COMMONS_UPLOAD_PAGE = "https://commons.wikimedia.org/wiki/Special:Upload"
UPLOADED_WITH_CATEGORY = "Media uploaded with inat2wiki"

# iNaturalist license code -> Commons Special:Upload wpLicense value
SUPPORTED_LICENSES = {
    "cc-by": "cc-by-4.0",
    "cc-by-sa": "cc-by-sa-4.0",
    "cc0": "Cc-zero",
}

# The negative lookahead rejects UUID links (/observations/1234abcd-...), whose
# leading digits would otherwise be read as an unrelated numeric id.
_OBSERVATION_URL_RE = re.compile(r"/observations/(\d+)(?![\w-])")
_BARE_ID_RE = re.compile(r"^\s*#?(\d+)\s*$")
_PHOTO_SIZE_RE = re.compile(r"/(square|thumb|small|medium|large)(\.\w+)?(?=$|\?)")
_PUBLIC_GEOPRIVACY = (None, "", "open")


class ObservationNotFound(Exception):
    """Raised when iNaturalist has no observation with the requested id."""


def extract_observation_id(text):
    """Return the observation id from a bare id or any iNaturalist observation URL.

    Works with every iNaturalist network domain (inaturalist.org, inaturalist.nz,
    inaturalist.ca, ...), with or without scheme, query string or trailing slash.
    Returns ``None`` when no id can be found.
    """
    if not text:
        return None
    match = _BARE_ID_RE.match(text) or _OBSERVATION_URL_RE.search(text)
    return match.group(1) if match else None


def request_observation_data(observation_id, timeout=20):
    """Fetch a single observation from the iNaturalist API."""
    response = requests.get(
        INAT_API_URL.format(observation_id=observation_id), timeout=timeout
    )
    if response.status_code == 404:
        raise ObservationNotFound(observation_id)
    response.raise_for_status()
    results = response.json().get("results") or []
    if not results:
        raise ObservationNotFound(observation_id)
    return results[0]


def original_photo_url(photo_url):
    """Point an iNaturalist photo URL to its original-size version."""
    if not photo_url:
        return ""
    return _PHOTO_SIZE_RE.sub(lambda m: "/original" + (m.group(2) or ""), photo_url)


def photo_extension(photo_url):
    """Guess the file extension of an iNaturalist photo, defaulting to jpeg."""
    path = urllib.parse.urlparse(photo_url or "").path
    match = re.search(r"\.(\w+)$", path)
    if not match:
        return "jpeg"
    extension = match.group(1).lower()
    return "jpeg" if extension == "jpg" else extension


def clean_category(category):
    """Normalise user input into a bare Commons category name (or '')."""
    if not category:
        return ""
    category = category.strip().strip("[]").strip().lstrip(":")
    # Drop a sort key ("Foo|sort") rather than merging it into the name.
    category = category.split("|")[0]
    category = re.sub(
        r"^(category|categoria|categoría|catégorie)\s*:\s*", "", category, flags=re.I
    )
    # Drop characters that would break out of the [[Category:...]] link.
    category = re.sub(r"[\[\]{}|<>#\n\r]", "", category)
    return category.replace("_", " ").strip()


_WIKITEXT_ESCAPES = {
    "|": "{{!}}",
    "[": "&#91;",
    "]": "&#93;",
    "{": "&#123;",
    "}": "&#125;",
    "<": "&lt;",
    ">": "&gt;",
}
_WIKITEXT_SPECIAL_RE = re.compile(r"[|\[\]{}<>]")


def escape_wikitext(text):
    """Neutralise wiki markup in free text typed by iNaturalist users.

    Without this, a place name such as ``"A | B }}[[Category:Spam]]"`` would cut
    the {{Information}} template short and add arbitrary categories.
    """
    if not text:
        return ""
    text = " ".join(str(text).split())  # no newlines inside template parameters
    return _WIKITEXT_SPECIAL_RE.sub(lambda m: _WIKITEXT_ESCAPES[m.group(0)], text)


def _str(value):
    return "" if value is None else str(value)


def _user_name(user):
    return user.get("name") or user.get("login_exact") or user.get("login") or ""


def location_is_public(observation):
    """Only share coordinates when neither the user nor the taxon hide them."""
    return (
        not observation.get("obscured")
        and observation.get("geoprivacy") in _PUBLIC_GEOPRIVACY
        and observation.get("taxon_geoprivacy") in _PUBLIC_GEOPRIVACY
    )


def _coordinates(observation):
    geojson = observation.get("geojson") or {}
    coordinates = geojson.get("coordinates") or []
    if len(coordinates) < 2 or not location_is_public(observation):
        return None
    lon, lat = coordinates[0], coordinates[1]
    return lat, lon


def build_upload_wikitext(observation, photo, extra_categories=()):
    """Return the Commons file description page for one observation photo."""
    user = observation.get("user") or {}
    taxon = observation.get("taxon") or {}
    taxon_name = taxon.get("name") or ""
    date = escape_wikitext(observation.get("observed_on"))
    place_guess = escape_wikitext(observation.get("place_guess"))

    description_parts = [escape_wikitext(taxon_name) or "Unidentified organism"]
    if place_guess:
        description_parts.append(place_guess)
    if date:
        description_parts.append(date)
    description = ", ".join(description_parts) + " (iNaturalist)."

    coordinates = _coordinates(observation)
    location = (
        f"\n{{{{Location|{coordinates[0]}|{coordinates[1]}|source:iNaturalist}}}}"
        if coordinates
        else ""
    )

    categories = [UPLOADED_WITH_CATEGORY]
    if clean_category(taxon_name):
        categories.append(clean_category(taxon_name))
    for category in extra_categories:
        category = clean_category(category)
        if category and category not in categories:
            categories.append(category)
    category_links = "\n".join(f"[[Category:{c}]]" for c in categories)

    information = textwrap.dedent(f"""\
        {{{{Information
        |description={description}
        |date={date}
        |source=https://www.inaturalist.org/photos/{_str(photo.get("id"))}
        |author=[https://www.inaturalist.org/users/{_str(user.get("id"))} {escape_wikitext(_user_name(user))}]
        |permission=
        |other versions=
        }}}}""")
    return (
        information
        + location
        + f"\n\n{{{{iNaturalist|{_str(observation.get('id'))}}}}}\n\n{{{{INaturalistreview}}}}\n"
        + category_links
    )


def build_upload_title(observation, photo):
    taxon_name = (observation.get("taxon") or {}).get("name") or "Unidentified"
    user_name = _user_name(observation.get("user") or {})
    parts = [taxon_name, user_name, _str(photo.get("id"))]
    title = " - ".join(p for p in parts if p)
    # Characters that are not allowed in Commons file names.
    title = re.sub(r"[#<>\[\]|{}:/\\]", "-", title)
    return f"{title}.{photo_extension(photo.get('url'))}"


def get_upload_params(observation, photo, extra_categories=()):
    """The Special:Upload parameters for a photo, or ``None`` if its license is not free."""
    license_code = SUPPORTED_LICENSES.get(photo.get("license_code"))
    if not license_code:
        return None
    return {
        "wpUploadDescription": build_upload_wikitext(
            observation, photo, extra_categories
        ),
        "wpLicense": license_code,
        "wpDestFile": build_upload_title(observation, photo),
        "wpSourceType": "url",
        "wpUploadFileURL": original_photo_url(photo.get("url")),
    }


def get_commons_url(observation, photo, extra_categories=()):
    """Return a prefilled Special:Upload URL, or ``None`` if the license is not free."""
    params = get_upload_params(observation, photo, extra_categories)
    if params is None:
        return None
    return (
        COMMONS_UPLOAD_PAGE
        + "?"
        + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    )


def normalize_campaigns(data):
    """Turn the parsed campaigns.yaml into the active campaigns, keyed by id."""
    if not isinstance(data, dict):
        return {}
    campaigns = {}
    for key, campaign in data.items():
        if not isinstance(campaign, dict) or not campaign.get("category"):
            continue
        if campaign.get("active", True):
            campaigns[str(key)] = {
                "name": campaign.get("name") or str(key),
                "category": clean_category(campaign["category"]),
                "url": campaign.get("url"),
            }
    return campaigns
