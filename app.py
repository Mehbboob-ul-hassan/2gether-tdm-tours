import json
import secrets
import re
import time

from pathlib import Path
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename


# =====================================================
# 1. PATHS & INITIAL SETUP
# =====================================================

BASE = Path(__file__).resolve().parent

INSTANCE = BASE / "instance"
SETTINGS_FILE = INSTANCE / "settings.json"
ADMIN_FILE = INSTANCE / "admin.json"
SECRET_FILE = INSTANCE / "secret_key.txt"

IMAGE_DIR = BASE / "static" / "images"

INSTANCE.mkdir(exist_ok=True)
IMAGE_DIR.mkdir(exist_ok=True, parents=True)


# =====================================================
# 2. SECRET KEY
# =====================================================

if SECRET_FILE.exists():
    SECRET_KEY = SECRET_FILE.read_text(
        encoding="utf-8"
    ).strip()

    if len(SECRET_KEY) < 32:
        raise RuntimeError("Invalid secret key.")

else:
    SECRET_KEY = secrets.token_hex(32)
    SECRET_FILE.write_text(
        SECRET_KEY,
        encoding="utf-8"
    )


# =====================================================
# 3. FLASK CONFIGURATION
# =====================================================

app = Flask(__name__)

app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=5 * 1024 * 1024
)


# =====================================================
# 4. DEFAULT WEBSITE SETTINGS
# =====================================================

DEFAULT_SETTINGS = {
    "site_title": "2GETHER TDM TOURS",

    "logo": "images/logo.png",

    "background": "images/background.jpg",

    "social_links": [
        {
            "name": "WhatsApp Community",
            "url": "https://chat.whatsapp.com/Ib7jzI646REKvTqfojkf8f",
            "type": "whatsapp",
            "logo_url": "",
            "profile_photo": ""
        },
        {
            "name": "Instagram",
            "url": "https://www.instagram.com/2gethertdmtours",
            "type": "instagram",
            "logo_url": "",
            "profile_photo": ""
        },
        {
            "name": "TikTok",
            "url": "https://www.tiktok.com/@2gethertdmtours",
            "type": "tiktok",
            "logo_url": "",
            "profile_photo": ""
        }
    ],

    "contacts": [
        {
            "name": "BOBi",
            "number": "+923475867765"
        },
        {
            "name": "ZEVOR",
            "number": "+923351790671"
        },
        {
            "name": "KAiROX",
            "number": "+923149201626"
        }
    ],

    "sections": []
}


# =====================================================
# 5. PLATFORM DETECTION
# =====================================================

PLATFORMS = {
    "chat.whatsapp.com": ("WhatsApp Community", "whatsapp"),
    "whatsapp.com": ("WhatsApp", "whatsapp"),

    "instagram.com": ("Instagram", "instagram"),

    "tiktok.com": ("TikTok", "tiktok"),

    "youtube.com": ("YouTube", "youtube"),
    "youtu.be": ("YouTube", "youtube"),

    "facebook.com": ("Facebook", "facebook"),
    "fb.com": ("Facebook", "facebook"),

    "discord.gg": ("Discord", "discord"),
    "discord.com": ("Discord", "discord"),

    "telegram.org": ("Telegram", "telegram"),
    "t.me": ("Telegram", "telegram"),

    "x.com": ("X", "x"),
    "twitter.com": ("X", "x"),

    "twitch.tv": ("Twitch", "twitch"),

    "linkedin.com": ("LinkedIn", "linkedin"),

    "snapchat.com": ("Snapchat", "snapchat"),

    "pinterest.com": ("Pinterest", "pinterest"),

    "reddit.com": ("Reddit", "reddit"),

    "spotify.com": ("Spotify", "spotify"),

    "steamcommunity.com": ("Steam", "steam"),

    "github.com": ("GitHub", "github"),

    "kick.com": ("Kick", "kick")
}

KNOWN_ICON_TYPES = {
    "whatsapp", "instagram", "tiktok", "youtube",
    "facebook", "discord", "telegram", "x",
    "twitch", "linkedin", "snapchat"
}

AUTO_PROFILE_TYPES = {
    "youtube", "github", "telegram", "discord", "twitch"
}


# =====================================================
# 6. JSON FUNCTIONS
# =====================================================

def load_json(path, default):

    if not path.exists():
        return default.copy()

    try:
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        if isinstance(data, dict):
            return data

    except (ValueError, OSError):
        pass

    return default.copy()


def save_json(path, data):

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    temporary.replace(path)


# =====================================================
# 7. WEBSITE SETTINGS
# =====================================================

def get_settings():

    settings = load_json(
        SETTINGS_FILE,
        DEFAULT_SETTINGS
    )

    for key, value in DEFAULT_SETTINGS.items():

        if key not in settings:

            settings[key] = (
                value.copy()
                if isinstance(value, (dict, list))
                else value
            )

    if not isinstance(settings.get("social_links"), list):
        settings["social_links"] = []

    if not isinstance(settings.get("contacts"), list):
        settings["contacts"] = []

    if not isinstance(settings.get("sections"), list):
        settings["sections"] = []

    for social in settings["social_links"]:
        if isinstance(social, dict) and "profile_photo" not in social:
            social["profile_photo"] = ""

    return settings


def save_settings(settings):

    save_json(SETTINGS_FILE, settings)


# =====================================================
# 8. URL VALIDATION
# =====================================================

def valid_url(value):

    if not isinstance(value, str):
        return False

    value = value.strip()

    if not value or len(value) > 2000:
        return False

    try:

        parsed = urlparse(value)

        if parsed.scheme not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        if parsed.username or parsed.password:
            return False

        parsed.port

        return True

    except (ValueError, AttributeError):
        return False


# =====================================================
# 9. AUTOMATIC PLATFORM DETECTION
# =====================================================

def detect_platform(url):

    if not valid_url(url):
        return "Website", "other"

    try:

        parsed = urlparse(url)

        host = (parsed.hostname or "").lower()

        host = host.removeprefix("www.")

        for domain, result in PLATFORMS.items():

            if host == domain or host.endswith("." + domain):
                return result

        return "Website", "other"

    except (ValueError, AttributeError):

        return "Website", "other"


# =====================================================
# 10. WEBSITE FAVICON + PROFILE PHOTO DETECTION
# =====================================================

def get_favicon_url(url):

    if not valid_url(url):
        return ""

    try:

        host = urlparse(url).hostname

        if not host:
            return ""

        return (
            "https://www.google.com/s2/favicons"
            f"?domain={host}&sz=128"
        )

    except (ValueError, AttributeError):
        return ""


def get_profile_photo(url, kind):
    """
    Auto-fetch profile photo for platforms where possible
    without login/API key.
    Returns empty string if not possible.
    """

    if not valid_url(url):
        return ""

    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        path = parsed.path.strip("/")

        # ---------- YOUTUBE ----------
        if kind == "youtube":
            parts = path.split("/")
            if len(parts) >= 2 and parts[0] == "channel":
                channel_id = parts[1]
                if channel_id:
                    return f"https://yt3.googleusercontent.com/{channel_id}"
            return ""

        # ---------- GITHUB ----------
        if kind == "github":
            username = path.split("/")[0] if path else ""
            if username:
                return f"https://github.com/{username}.png"
            return ""

        # ---------- TELEGRAM ----------
        if kind == "telegram":
            return ""

        # ---------- DISCORD ----------
        if kind == "discord":
            return ""

        # ---------- TWITCH ----------
        if kind == "twitch":
            return ""

        return ""

    except (ValueError, AttributeError):
        return ""


def get_link_information(url, custom_name=""):

    name, kind = detect_platform(url)

    if kind == "other" and custom_name:
        name = custom_name.strip()[:80]

    logo_url = "" if kind in KNOWN_ICON_TYPES else get_favicon_url(url)

    profile_photo = ""
    if kind in AUTO_PROFILE_TYPES:
        profile_photo = get_profile_photo(url, kind)

    return {
        "name": name,
        "type": kind,
        "logo_url": logo_url,
        "profile_photo": profile_photo,
        "can_auto_profile": kind in AUTO_PROFILE_TYPES
    }


# =====================================================
# 11. ADMIN & SECURITY
# =====================================================

def admin_exists():

    return ADMIN_FILE.exists()


def csrf_token():

    if "csrf_token" not in session:

        session["csrf_token"] = secrets.token_urlsafe(32)

    return session["csrf_token"]


@app.context_processor
def inject_csrf():

    return {
        "csrf_token": csrf_token
    }


def check_csrf():

    submitted = (
        request.form.get("csrf_token", "")
        or request.headers.get("X-CSRFToken", "")
    )

    expected = session.get("csrf_token", "")

    return (
        bool(expected)
        and bool(submitted)
        and secrets.compare_digest(
            submitted,
            expected
        )
    )


def owner_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("owner_logged_in"):

            return redirect(
                url_for("admin_login")
            )

        return function(*args, **kwargs)

    return wrapper


# =====================================================
# 12. IMAGE UPLOAD
# =====================================================

def upload_image(field, current, prefix="img"):

    file = request.files.get(field)

    if not file or not file.filename:
        return current

    extension = Path(
        secure_filename(file.filename)
    ).suffix.lower()

    allowed_extensions = {
        ".png",
        ".jpg",
        ".jpeg",
        ".webp"
    }

    if extension not in allowed_extensions:

        raise ValueError(
            "Only PNG, JPG, JPEG and WEBP images are allowed."
        )

    filename = (
        f"{prefix}_{secrets.token_hex(8)}"
        f"_{int(time.time())}{extension}"
    )

    destination = IMAGE_DIR / filename

    file.save(destination)

    return "images/" + filename


# =====================================================
# 13. PUBLIC WEBSITE
# =====================================================

@app.route("/")
def home():

    settings = get_settings()

    return render_template(
        "index.html",
        settings=settings
    )


# =====================================================
# 14. ADMIN LOGIN / FIRST TIME SETUP
# =====================================================

@app.route("/admin", methods=["GET", "POST"])
def admin_login():

    if session.get("owner_logged_in"):

        return redirect(
            url_for("admin_dashboard")
        )

    setup_mode = not admin_exists()

    if request.method == "POST":

        if not check_csrf():

            flash(
                "Security verification failed.",
                "error"
            )

            return redirect(
                url_for("admin_login")
            )

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get(
            "password", ""
        )

        if len(username) < 3 or len(username) > 40:

            flash(
                "Username must contain 3 to 40 characters.",
                "error"
            )

            return redirect(
                url_for("admin_login")
            )

        if len(password) < 12:

            flash(
                "Password must have at least 12 characters.",
                "error"
            )

            return redirect(
                url_for("admin_login")
            )

        if setup_mode:

            save_json(
                ADMIN_FILE,
                {
                    "username": username,
                    "password_hash": generate_password_hash(password)
                }
            )

            if not SETTINGS_FILE.exists():

                save_settings(DEFAULT_SETTINGS)

        else:

            admin = load_json(ADMIN_FILE, {})

            stored_username = admin.get("username", "")
            stored_hash = admin.get("password_hash", "")

            username_ok = (
                isinstance(stored_username, str)
                and secrets.compare_digest(
                    username,
                    stored_username
                )
            )

            try:

                password_ok = (
                    bool(stored_hash)
                    and check_password_hash(
                        stored_hash,
                        password
                    )
                )

            except (ValueError, TypeError):

                password_ok = False

            if not (username_ok and password_ok):

                flash(
                    "Incorrect username or password.",
                    "error"
                )

                return redirect(
                    url_for("admin_login")
                )

        session.clear()

        session["owner_logged_in"] = True

        session["csrf_token"] = secrets.token_urlsafe(32)

        return redirect(
            url_for("admin_dashboard")
        )

    return render_template(
        "admin_login.html",
        setup_mode=setup_mode
    )


# =====================================================
# 15. ADMIN DASHBOARD
# =====================================================

@app.route("/admin/dashboard")
@owner_required
def admin_dashboard():

    return render_template(
        "admin_dashboard.html",
        settings=get_settings()
    )


# =====================================================
# 16. AUTOMATIC LINK DETECTION API
# =====================================================

@app.route("/admin/detect", methods=["POST"])
@owner_required
def detect():

    if not check_csrf():

        return jsonify({
            "error": "Security verification failed."
        }), 403

    data = request.get_json(silent=True) or {}

    url = data.get("url", "")

    if not valid_url(url):

        return jsonify({
            "error": "Enter a valid HTTP/HTTPS link."
        }), 400

    information = get_link_information(url)

    return jsonify({
        "name": information["name"],
        "type": information["type"],
        "logo_url": information["logo_url"],
        "profile_photo": information["profile_photo"],
        "can_auto_profile": information["can_auto_profile"]
    })


# =====================================================
# 17. SAVE & PUBLISH WEBSITE
# =====================================================

@app.route("/admin/save", methods=["POST"])
@owner_required
def save():

    if not check_csrf():

        flash(
            "Security verification failed.",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    settings = get_settings()

    try:

        # ---------------------------------------------
        # WEBSITE TITLE
        # ---------------------------------------------

        title = request.form.get(
            "site_title", ""
        ).strip()

        if not title or len(title) > 80:

            raise ValueError(
                "Enter a website title (maximum 80 characters)."
            )

        # ---------------------------------------------
        # SOCIAL LINKS
        # ---------------------------------------------

        names = request.form.getlist("social_name[]")
        urls = request.form.getlist("social_url[]")

        if len(names) != len(urls) or len(names) > 20:

            raise ValueError(
                "Invalid social links."
            )

        socials = []

        for index, (name, url) in enumerate(zip(names, urls)):

            name = name.strip()
            url = url.strip()

            if not name and not url:
                continue

            if not valid_url(url):

                raise ValueError(
                    "Enter a valid URL for every social link."
                )

            information = get_link_information(
                url,
                name
            )

            old_photo = ""
            existing_rows = request.form.getlist("social_existing_photo[]")
            if index < len(existing_rows):
                old_photo = existing_rows[index].strip()

            uploaded_photo = upload_image(
                f"social_photo_{index}",
                "",
                prefix="profile"
            )

            final_photo = (
                uploaded_photo
                or old_photo
                or information["profile_photo"]
            )

            socials.append({
                "name": information["name"],
                "url": url,
                "type": information["type"],
                "logo_url": information["logo_url"],
                "profile_photo": final_photo
            })

        # ---------------------------------------------
        # CONTACTS
        # ---------------------------------------------

        contact_names = request.form.getlist(
            "contact_name[]"
        )

        contact_numbers = request.form.getlist(
            "contact_number[]"
        )

        if (
            len(contact_names) != len(contact_numbers)
            or len(contact_names) > 20
        ):

            raise ValueError(
                "Invalid contact information."
            )

        contacts = []

        for name, number in zip(
            contact_names,
            contact_numbers
        ):

            name = name.strip()
            number = number.strip()

            if not name and not number:
                continue

            digits = re.sub(
                r"\D",
                "",
                number
            )

            if not name or not (7 <= len(digits) <= 15):

                raise ValueError(
                    "Enter a valid contact name and phone number."
                )

            contacts.append({
                "name": name,
                "number": number
            })

        # ---------------------------------------------
        # DYNAMIC SECTIONS
        # ---------------------------------------------

        section_titles = request.form.getlist(
            "section_title[]"
        )

        section_descriptions = request.form.getlist(
            "section_description[]"
        )

        section_urls = request.form.getlist(
            "section_url[]"
        )

        section_positions = request.form.getlist(
            "section_position[]"
        )

        lengths = {
            len(section_titles),
            len(section_descriptions),
            len(section_urls),
            len(section_positions)
        }

        if len(lengths) != 1 or len(section_titles) > 20:

            raise ValueError(
                "Invalid section information."
            )

        allowed_positions = {
            "before_social",
            "after_social",
            "before_contact",
            "after_contact"
        }

        sections = []

        for title, description, url, position in zip(
            section_titles,
            section_descriptions,
            section_urls,
            section_positions
        ):

            title = title.strip()
            description = description.strip()
            url = url.strip()

            if not title and not description and not url:
                continue

            if (
                not title
                or len(title) > 80
                or len(description) > 500
            ):

                raise ValueError(
                    "Enter a valid section title and description."
                )

            if url and not valid_url(url):

                raise ValueError(
                    "Section link must be a valid HTTP/HTTPS URL."
                )

            if position not in allowed_positions:

                raise ValueError(
                    "Invalid section position."
                )

            information = (
                get_link_information(url)
                if url
                else {
                    "name": "",
                    "type": "other",
                    "logo_url": "",
                    "profile_photo": ""
                }
            )

            sections.append({
                "title": title,
                "description": description,
                "url": url,
                "position": position,
                "link_name": information["name"],
                "type": information["type"],
                "logo_url": information["logo_url"],
                "profile_photo": information.get("profile_photo", "")
            })

        # ---------------------------------------------
        # IMAGE UPLOADS (Logo & Background)
        # ---------------------------------------------

        new_logo = upload_image(
            "logo_file",
            settings["logo"],
            prefix="logo"
        )

        new_background = upload_image(
            "background_file",
            settings["background"],
            prefix="bg"
        )

        # ---------------------------------------------
        # FINAL SETTINGS
        # ---------------------------------------------

        settings["site_title"] = title

        settings["social_links"] = socials

        settings["contacts"] = contacts

        settings["sections"] = sections

        settings["logo"] = new_logo

        settings["background"] = new_background

        # ---------------------------------------------
        # PUBLISH
        # ---------------------------------------------

        save_settings(settings)

        flash(
            "Website updated and published successfully!",
            "success"
        )

    except ValueError as error:

        flash(
            str(error),
            "error"
        )

    except OSError:

        flash(
            "Unable to save files. Check folder permissions.",
            "error"
        )

    return redirect(
        url_for("admin_dashboard")
    )


# =====================================================
# 18. ADMIN LOGOUT
# =====================================================

@app.route("/admin/logout", methods=["POST"])
@owner_required
def admin_logout():

    if not check_csrf():

        flash(
            "Security verification failed.",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    session.clear()

    return redirect(
        url_for("admin_login")
    )


# =====================================================
# 19. FILE SIZE ERROR
# =====================================================

@app.errorhandler(413)
def file_too_large(error):

    flash(
        "Image exceeds the 5 MB upload limit.",
        "error"
    )

    return redirect(
        url_for("admin_dashboard")
    )


# =====================================================
# 20. RUN SERVER
# =====================================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )