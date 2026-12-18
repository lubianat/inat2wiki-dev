import logging
import os

import requests
import yaml
from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_bootstrap import Bootstrap5
from flask_babel import Babel, gettext as _

from wdcuration import lookup_id
from commons import (
    UPLOADED_WITH_CATEGORY,
    ObservationNotFound,
    clean_category,
    extract_observation_id,
    get_commons_url,
    location_is_public,
    original_photo_url,
    request_observation_data,
)

__version__ = "0.1.0"

# Load environment variables
load_dotenv()

# Initialize Flask app
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["BABEL_DEFAULT_LOCALE"] = "en"
app.config["BABEL_TRANSLATION_DIRECTORIES"] = "translations"

# Initialize extensions
Bootstrap5(app)

SUPPORTED_LANGUAGES = ["en", "es", "pt"]

CAMPAIGNS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "campaigns.yaml"
)
UPLOADED_GALLERY_URL = (
    "https://superzerocool.toolforge.org/commons/category/Media_uploaded_with_inat2wiki"
)
UPLOADED_CATEGORY_URL = "https://commons.wikimedia.org/wiki/Category:" + (
    UPLOADED_WITH_CATEGORY.replace(" ", "_")
)

logger = logging.getLogger(__name__)


def load_campaigns(path=CAMPAIGNS_FILE):
    """Load the active campaigns from the YAML file, keyed by campaign id."""
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError):
        logger.exception("Could not read campaigns file %s", path)
        return {}
    if not isinstance(data, dict):
        logger.error("Campaigns file %s must contain a mapping", path)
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


# Define the locale selector function
def get_locale():
    # Check for language in URL parameters
    lang = request.args.get("lang")
    if lang in SUPPORTED_LANGUAGES:
        session["lang"] = lang
        return lang
    # Check for language in session
    if (lang := session.get("lang")) in SUPPORTED_LANGUAGES:
        return lang
    # Fallback to browser's accepted languages
    return request.accept_languages.best_match(SUPPORTED_LANGUAGES) or "en"


# Initialize Babel with the locale selector
babel = Babel(app, locale_selector=get_locale)


# Store selected locale in g.locale for templates
@app.before_request
def before_request():
    g.locale = get_locale()


@app.context_processor
def inject_links():
    return {
        "uploaded_gallery_url": UPLOADED_GALLERY_URL,
        "uploaded_category_url": UPLOADED_CATEGORY_URL,
    }


@app.route("/set-lang/<lang>")
def set_lang(lang):
    if lang in SUPPORTED_LANGUAGES:
        session["lang"] = lang
    return redirect(request.referrer or url_for("index"))


@app.route("/")
def index():
    greeting = _("Welcome to iNat2Wiki!")
    return render_template("index.html", greeting=greeting)


@app.route("/about")
def about():
    title = _("About iNat2Wiki")
    return render_template("about.html", title=title)


def _upload_options(values):
    """Only forward the options we understand (never arbitrary url_for kwargs)."""
    return {
        k: v for k in ("campaign", "category") if (v := (values.get(k) or "").strip())
    }


@app.route("/parse/", methods=["GET", "POST"])
@app.route("/parse", methods=["GET", "POST"])
def parse_obs_base():
    raw = (
        request.form.get("obs_id")
        if request.method == "POST"
        else request.args.get("obs_id")
    )
    if raw is not None:
        obs_id = extract_observation_id(raw)
        options = _upload_options(request.values)
        if obs_id:
            return redirect(url_for("parse_obs", observation_id=obs_id, **options))
        flash(
            _("Could not find an observation id in “%(text)s”.", text=raw.strip())
            if raw.strip()
            else _("Please enter an observation id or URL.")
        )
    options = _upload_options(request.values)
    return render_template(
        "parse.html",
        title=_("Parse observation"),
        campaigns=load_campaigns(),
        # Keep the user's choices when the form is shown again after an error.
        campaign_id=options.get("campaign", ""),
        custom_category=clean_category(options.get("category", "")),
    )


def _lookup_qid(observation_data):
    taxon = observation_data.get("taxon") or {}
    taxon_id = taxon.get("min_species_taxon_id") or taxon.get("id")
    if not taxon_id:
        return ""
    try:
        return lookup_id(taxon_id, "P3151", default="") or ""
    except Exception:  # Wikidata being down should not break the page
        logger.exception("Wikidata lookup failed for taxon %s", taxon_id)
        return ""


@app.route("/parse/<observation_id>", methods=["GET"])
def parse_obs(observation_id):
    obs_id = extract_observation_id(observation_id)
    if not obs_id:
        return not_found_error(None)
    if obs_id != observation_id:
        return redirect(
            url_for("parse_obs", observation_id=obs_id, **_upload_options(request.args))
        )

    try:
        observation_data = request_observation_data(obs_id)
    except ObservationNotFound:
        message = _("Observation %(id)s was not found on iNaturalist.", id=obs_id)
        return render_template("404.html", message=message), 404
    except (requests.RequestException, ValueError):
        logger.exception("Could not fetch observation %s", obs_id)
        message = _("Could not reach iNaturalist. Please try again in a moment.")
        return render_template("500.html", message=message), 502

    campaigns = load_campaigns()
    campaign_id = request.args.get("campaign", "")
    campaign = campaigns.get(campaign_id)
    custom_category = clean_category(request.args.get("category", ""))
    extra_categories = [
        c for c in (campaign and campaign["category"], custom_category) if c
    ]

    photos = []
    for photo in observation_data.get("photos") or []:
        photos.append(
            {
                **photo,
                "url": original_photo_url(photo.get("url")),
                "upload_url": get_commons_url(
                    observation_data, photo, extra_categories
                ),
            }
        )

    return render_template(
        "parse.html",
        observation_data=observation_data,
        photos=photos,
        qid=_lookup_qid(observation_data),
        title=_("Observation Details"),
        campaigns=campaigns,
        campaign_id=campaign_id if campaign else "",
        custom_category=custom_category,
        extra_categories=extra_categories,
        location_public=location_is_public(observation_data),
    )


@app.errorhandler(404)
def not_found_error(error):
    message = _("Page not found")
    return render_template("404.html", message=message), 404


@app.errorhandler(500)
def internal_error(error):
    logger.error("Internal error: %s", error)
    message = _("An internal error occurred")
    return render_template("500.html", message=message), 500


if __name__ == "__main__":
    app.run(debug=True)
