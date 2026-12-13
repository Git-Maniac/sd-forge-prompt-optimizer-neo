# Looks up tags on Danbooru and e621 and counts their posts.
#
# Pony XL and Illustrious XL were trained on images from these two sites, so a tag with many
# posts there is a tag the model knows well. A tag with few or no posts is a guess.
#
# Only the tag names are sent to the two sites, nothing else (no prompt, no names, no paths).
# Every answer is saved in cache/tag_cache.json, so a tag is asked only once.
# No extra packages are needed (only what comes with Python).

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

# A neutral name for the requests. The sites ask for one.
USER_AGENT = "prompt-optimizer-neo/1.0"

# Seconds to wait after every request (the two sites have rate limits)
DELAY = 0.6

# After how many days a saved answer is asked again (the post counts change slowly).
# This is the default of the setting "Tag cache expires after (days)". The only place where the number is written.
CACHE_DAYS_DEFAULT = 30

# The addresses of the two sites. They are the defaults of the settings "Danbooru URL" and "e621 URL".
# The only place where the addresses are written.
DEFAULT_SITE_URLS = {
    "danbooru": "https://danbooru.donmai.us",
    "e621": "https://e621.net",
}

# The addresses that are used now. They start as the defaults, set_site_url() changes them.
SITES = dict(DEFAULT_SITE_URLS)


# Sets the address of one site (from the settings). An empty address, or one that does not start
# with http:// or https://, is not used: the default address is taken instead.
def set_site_url(site, url):
    url = str(url or "").strip().rstrip("/")

    if not url.lower().startswith(("http://", "https://")):
        url = DEFAULT_SITE_URLS[site]

    SITES[site] = url

# Tags that only Pony XL knows. They are not on any of the two sites, so they can not be looked up.
# (They can only be tested with images.)
PONY_PREFIXES = ("score_", "source_", "rating_")

# The folder of this extension and the cache file in it
EXTENSION_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_FILE = os.path.join(EXTENSION_FOLDER, "cache", "tag_cache.json")


# True if the tag is a Pony only tag like "score_9" or "source_furry"
def is_pony_tag(tag):
    return tag.startswith(PONY_PREFIXES)


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

# Reads the cache file. A missing or broken file gives an empty cache.
# Tags without posts on both sites that an older version saved are removed (see drop_if_unknown).
def load_cache():
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            cache = json.load(file)
    except (OSError, ValueError):
        return {}

    # the tag names of all entries (an entry key looks like "danbooru:long_hair")
    tags = set()
    for key in cache:
        tags.add(key.split(":", 1)[1])

    for tag in tags:
        drop_if_unknown(cache, tag)

    return cache


# Deletes the cache file. Gives True if a file was deleted, False if there was none (or it could not be deleted).
def reset_cache():
    if not os.path.isfile(CACHE_FILE):
        return False

    try:
        os.remove(CACHE_FILE)
    except OSError as error:
        print(f"[Prompt Optimizer] could not delete the cache: {error}")
        return False

    return True


def save_cache(cache):
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as file:
            json.dump(cache, file, ensure_ascii=False, indent=1)
    except OSError as error:
        print(f"[Prompt Optimizer] could not save the cache: {error}")


# ---------------------------------------------------------------------------
# Questions to the sites
# ---------------------------------------------------------------------------

# Asks a site and gives the answer as Python data. Tries up to 4 times.
def ask_site(url):
    last_error = None

    for attempt in range(1, 5):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            last_error = error
            # 429 = too many requests, 5xx = problem at the site: wait longer and try again
            if error.code == 429 or error.code >= 500:
                time.sleep(5 * attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            time.sleep(3 * attempt)

    raise last_error


def make_url(site, page, params):
    return f"{SITES[site]}/{page}.json?{urllib.parse.urlencode(params)}"


# Gives the number of posts of a tag, or None if the site does not have this tag.
def get_post_count(site, tag):
    # without a * in the name, "name_matches" gives only the tag itself
    answer = ask_site(make_url(site, "tags", {"search[name_matches]": tag, "limit": 20}))
    time.sleep(DELAY)

    for item in answer:
        if item.get("name") == tag:
            return int(item.get("post_count", 0))
    return None


# Gives the name that replaces this tag (an "alias"), or None.
def get_alias(site, tag):
    answer = ask_site(make_url(site, "tag_aliases", {"search[antecedent_name]": tag, "limit": 10}))
    time.sleep(DELAY)

    for item in answer:
        if item.get("status") == "active" and item.get("consequent_name"):
            return item["consequent_name"]
    return None


# Looks up one tag on one site. Gives a small dictionary:
#   found       True if the site has this tag
#   posts       its number of posts
#   alias       the tag that replaces it (or None)
#   alias_posts the number of posts of that tag
#   error       True if the question failed (no internet, site down, ...)
#   checked     the time of the question (seconds), to know when the answer is too old
def look_up_on_site(site, tag):
    result = {"found": False, "posts": 0, "alias": None, "alias_posts": 0, "error": False, "checked": time.time()}

    try:
        posts = get_post_count(site, tag)
        if posts is not None:
            result["found"] = True
            result["posts"] = posts
            return result

        # not a tag on this site: maybe the site replaces it by another one
        alias = get_alias(site, tag)
        if alias:
            result["alias"] = alias
            result["alias_posts"] = get_post_count(site, alias) or 0
    except Exception as error:
        print(f"[Prompt Optimizer] lookup failed at {site} / {tag}: {error}")
        result["error"] = True

    return result


# True if a saved answer can still be used.
# max_age_days = 0 means: the answer never gets too old.
def is_fresh(entry, max_age_days):
    # a failed question is always asked again
    if entry["error"]:
        return False

    if max_age_days <= 0:
        return True

    # an answer without a time (saved by an older version) is treated as too old
    checked = entry.get("checked")
    if checked is None:
        return False

    age_days = (time.time() - checked) / 86400
    return age_days <= max_age_days


# Gives the result for one tag on one site. Takes it from the cache if it is there and not too old.
# "cache" is changed by this function (a new answer is added).
def get_result(cache, site, tag, max_age_days):
    key = f"{site}:{tag}"

    if key in cache and is_fresh(cache[key], max_age_days):
        return cache[key]

    result = look_up_on_site(site, tag)
    cache[key] = result
    return result


# Removes a tag from the cache if it has no posts on Danbooru and on e621 (and no failed question).
# Such a tag is asked again every time. So a tag that is added to a site later is found at once,
# and the cache only holds tags that are worth keeping.
def drop_if_unknown(cache, tag):
    danbooru = cache.get(f"danbooru:{tag}")
    e621 = cache.get(f"e621:{tag}")

    # the tag was not asked on both sites (yet): nothing to decide
    if danbooru is None or e621 is None:
        return

    if danbooru["error"] or e621["error"]:
        return

    if effective_posts(danbooru) == 0 and effective_posts(e621) == 0:
        del cache[f"danbooru:{tag}"]
        del cache[f"e621:{tag}"]


# ---------------------------------------------------------------------------
# Text for the table
# ---------------------------------------------------------------------------

# The number of posts that counts: the tag itself, or the tag that replaces it
def effective_posts(result):
    if result["found"]:
        return result["posts"]
    if result["alias"]:
        return result["alias_posts"]
    return 0


# A short remark about one site, or "" if everything is fine
def make_remark(site_name, result):
    if result["error"]:
        return f"{site_name}: error (no answer)"
    if result["found"]:
        return ""
    if result["alias"]:
        return f"{site_name}: alias of {result['alias']}"
    return f"{site_name}: not found"


# Makes one row for the table: [tag, Danbooru posts, e621 posts, note]
def make_row(tag, danbooru, e621):
    remarks = [make_remark("Danbooru", danbooru), make_remark("e621", e621)]
    remarks = [remark for remark in remarks if remark != ""]

    # no posts on both sites: the model most likely does not know this tag
    no_posts = effective_posts(danbooru) == 0 and effective_posts(e621) == 0
    has_error = danbooru["error"] or e621["error"]
    if no_posts and not has_error:
        remarks.append("NOT KNOWN on both sites")

    return [tag, effective_posts(danbooru), effective_posts(e621), "; ".join(remarks)]


# The row of a Pony only tag (it is not looked up)
def make_pony_row(tag):
    return [tag, 0, 0, "Pony XL tag, not on the sites (test it with images)"]
