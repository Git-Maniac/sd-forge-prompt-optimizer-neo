# Looks up tags on Danbooru and e621: number of posts, category, deprecated flag, implications,
# related tags and (for unknown tags) suggestions.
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

# A "tag" with more words than this is most likely a sentence (real tags are short, like "large_breasts")
MAX_TAG_WORDS = 5

# How many related tags, reverse aliases and suggestions are shown for one site (more would make the table too wide)
MAX_RELATED = 5
MAX_SUGGESTIONS = 3
MAX_ALIASES = 5

# The number of the tag categories of the two sites (the sites send numbers, we show names)
DANBOORU_CATEGORIES = {0: "general", 1: "artist", 3: "copyright", 4: "character", 5: "meta"}
E621_CATEGORIES = {0: "general", 1: "artist", 3: "copyright", 4: "character", 5: "species", 6: "invalid", 7: "meta", 8: "lore"}
CATEGORY_NAMES = {"danbooru": DANBOORU_CATEGORIES, "e621": E621_CATEGORIES}

# Saved answers of an older version have not the newer fields (category, ...). With this number
# they are asked again once. Change the number when the fields of an answer change.
RESULT_VERSION = 3

# The cache keys of tag pairs start with this ("combo|danbooru|long_hair|blue_eyes", the two tags sorted)
COMBO_PREFIX = "combo|"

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
# Answers with 0 posts that an older version saved are removed (see drop_zero_posts).
def load_cache():
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            cache = json.load(file)
    except (OSError, ValueError):
        return {}

    # the tag names of all entries (an entry key looks like "danbooru:long_hair")
    tags = set()
    for key in cache:
        # the entries of tag pairs ("combo|...") are not tag answers
        if key.startswith(COMBO_PREFIX):
            continue
        tags.add(key.split(":", 1)[1])

    for tag in tags:
        drop_zero_posts(cache, tag)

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


# Gives the entry of a tag (a dictionary with "post_count", "category", ...), or None if the site does not have this tag.
def get_tag_info(site, tag):
    # without a * in the name, "name_matches" gives only the tag itself
    answer = ask_site(make_url(site, "tags", {"search[name_matches]": tag, "limit": 20}))
    time.sleep(DELAY)

    for item in answer:
        if item.get("name") == tag:
            return item
    return None


# Gives the number of posts of a tag, or None if the site does not have this tag.
def get_post_count(site, tag):
    item = get_tag_info(site, tag)
    if item is None:
        return None
    return int(item.get("post_count", 0))


# Gives the name that replaces this tag (an "alias"), or None.
def get_alias(site, tag):
    answer = ask_site(make_url(site, "tag_aliases", {"search[antecedent_name]": tag, "limit": 10}))
    time.sleep(DELAY)

    for item in answer:
        if item.get("status") == "active" and item.get("consequent_name"):
            return item["consequent_name"]
    return None


# Gives the tags that this tag implies (a tag that is always added with it). The list can be empty.
def get_implications(site, tag):
    answer = ask_site(make_url(site, "tag_implications", {"search[antecedent_name]": tag, "limit": 20}))
    time.sleep(DELAY)

    implied = []
    for item in answer:
        if item.get("status") == "active" and item.get("consequent_name"):
            implied.append(item["consequent_name"])
    return implied


# Gives the tags that often come with this tag, the best first.
# Danbooru: an extra question. e621: they are already in the entry of the tag (a text like "hair 300 female 251").
def get_related(site, tag, item):
    related = []

    if site == "danbooru":
        answer = ask_site(make_url(site, "related_tag", {"query": tag, "limit": 20, "order": "Cosine"}))
        time.sleep(DELAY)

        for entry in answer.get("related_tags", []):
            related_tag = entry.get("tag", {})
            # the tag itself is in the list, and only normal tags (category 0) are interesting
            if related_tag.get("name") != tag and related_tag.get("category") == 0:
                related.append(related_tag["name"])
    else:
        # the text is "name count name count ..."
        words = str(item.get("related_tags") or "").split()
        for name in words[0::2]:
            if name != tag:
                related.append(name)

    return related[:MAX_RELATED]


# Gives the names that are replaced by this tag (other spellings that lead to it). The list can be empty.
def get_reverse_aliases(site, tag):
    answer = ask_site(make_url(site, "tag_aliases", {"search[consequent_name]": tag, "limit": 20}))
    time.sleep(DELAY)

    names = []
    for item in answer:
        if item.get("status") == "active" and item.get("antecedent_name"):
            names.append(item["antecedent_name"])
    return names[:MAX_ALIASES]


# Gives tags that look like a (misspelled or incomplete) tag, with their posts: [(name, posts), ...]
def get_suggestions(site, tag):
    if site == "danbooru":
        url = make_url(site, "autocomplete", {"search[query]": tag, "search[type]": "tag_query", "limit": 10})
        name_key = "value"
    else:
        url = make_url(site, "tags/autocomplete", {"search[name_matches]": tag})
        name_key = "name"

    answer = ask_site(url)
    time.sleep(DELAY)

    suggestions = []
    for item in answer:
        name = item.get(name_key)
        posts = int(item.get("post_count", 0))
        if name and name != tag and posts > 0:
            suggestions.append((name, posts))
    return suggestions[:MAX_SUGGESTIONS]


# Runs a question for the extra information. If it fails, the default is given:
# a missing extra (like the related tags) must not make the whole answer an "error".
def try_extra(function, default, *arguments):
    try:
        return function(*arguments)
    except Exception as error:
        print(f"[Prompt Optimizer] extra lookup failed ({function.__name__}): {error}")
        return default


# Looks up one tag on one site. Gives a small dictionary:
#   found       True if the site has this tag
#   posts       its number of posts
#   alias       the tag that replaces it (or None)
#   alias_posts the number of posts of that tag
#   category    the category of the tag as a name ("general", "artist", ...), or ""
#   deprecated  True if the site says the tag should not be used any more (only Danbooru says this)
#   implies     the tags that this tag implies (a list)
#   related     the tags that often come with it (a list)
#   reverse_aliases  other spellings that lead to this tag (a list)
#   suggestions similar tags for an unknown tag (a list of [name, posts]), filled by add_suggestions
#   error       True if the question failed (no internet, site down, ...)
#   checked     the time of the question (seconds), to know when the answer is too old
#   v           the version of this dictionary (RESULT_VERSION)
def look_up_on_site(site, tag):
    result = {
        "found": False, "posts": 0, "alias": None, "alias_posts": 0,
        "category": "", "deprecated": False, "implies": [], "related": [], "reverse_aliases": [], "suggestions": [],
        "error": False, "checked": time.time(), "v": RESULT_VERSION,
    }

    try:
        item = get_tag_info(site, tag)
        if item is not None:
            result["found"] = True
            result["posts"] = int(item.get("post_count", 0))
            result["category"] = CATEGORY_NAMES[site].get(item.get("category"), "")
            result["deprecated"] = bool(item.get("is_deprecated", False))

            # the extras only for a tag that exists
            result["implies"] = try_extra(get_implications, [], site, tag)
            result["related"] = try_extra(get_related, [], site, tag, item)
            result["reverse_aliases"] = try_extra(get_reverse_aliases, [], site, tag)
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


# For a tag that has no posts on both sites: asks both sites for similar tags (the answers go into the two results).
# Not for a sentence (it would find nothing), and not if a question failed.
def add_suggestions(tag, danbooru, e621):
    if effective_posts(danbooru) != 0 or effective_posts(e621) != 0:
        return
    if danbooru["error"] or e621["error"]:
        return
    if tag.count("_") + 1 > MAX_TAG_WORDS:
        return

    danbooru["suggestions"] = try_extra(get_suggestions, [], "danbooru", tag)
    e621["suggestions"] = try_extra(get_suggestions, [], "e621", tag)


# ---------------------------------------------------------------------------
# Posts with two tags together
# ---------------------------------------------------------------------------

# Asks one site how many posts have both tags. Gives a dictionary:
#   posts   the number (None if the site can not count it, Danbooru does this for very common pairs)
#   capped  True if the number is only the lower limit (e621)
#   error   True if the question failed
#   checked, v   like in the answer of a tag
def look_up_combination(site, tag, partner):
    result = {"posts": None, "capped": False, "error": False, "checked": time.time(), "v": RESULT_VERSION}
    tags = f"{tag} {partner}"

    try:
        if site == "danbooru":
            answer = ask_site(make_url(site, "counts/posts", {"tags": tags}))
            posts = answer.get("counts", {}).get("posts")
            result["posts"] = None if posts is None else int(posts)
        else:
            answer = ask_site(make_url(site, "posts/count", {"tags": tags}))
            result["posts"] = int(answer.get("count", 0))
            result["capped"] = bool(answer.get("capped", False))
        time.sleep(DELAY)
    except Exception as error:
        print(f"[Prompt Optimizer] pair lookup failed at {site} / {tags}: {error}")
        result["error"] = True

    return result


# Gives the pair answers for one tag and the tag before it: {"danbooru": answer, "e621": answer}.
# A site is only asked if it has both tags with posts (the cache has the answer of the partner, see get_result).
# The answers are saved in the cache; the two tags are sorted for the key, so "a + b" and "b + a" are one entry.
def get_combinations(cache, tag, partner, results, max_age_days):
    combinations = {}

    if not partner or is_pony_tag(tag) or is_pony_tag(partner):
        return combinations

    first, second = sorted([tag, partner])

    for site in SITES:
        partner_result = cache.get(f"{site}:{partner}")
        own_result = results[site]

        # both tags must exist on the site, otherwise the number is 0 and a question is a waste
        if not own_result["found"] or own_result["posts"] == 0:
            continue
        if partner_result is None or not partner_result["found"]:
            continue

        key = f"{COMBO_PREFIX}{site}|{first}|{second}"
        entry = cache.get(key)
        if entry is None or not is_fresh(entry, max_age_days):
            entry = look_up_combination(site, first, second)
            cache[key] = entry

        combinations[site] = entry

    return combinations


# True if a saved answer can still be used.
# max_age_days = 0 means: the answer never gets too old.
def is_fresh(entry, max_age_days):
    # a failed question is always asked again
    if entry["error"]:
        return False

    # an answer of an older version has not all fields
    if entry.get("v") != RESULT_VERSION:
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


# Removes the answers with 0 posts from the cache, for every site on its own.
# A tag with 0 posts on Danbooru or on e621 is still shown in the table, but that answer is not kept:
# the site is asked again next time, so a tag that is added there later is found at once.
# The answer of the other site stays in the cache if it has posts. A failed question (error) is not touched.
def drop_zero_posts(cache, tag):
    for site in SITES:
        key = f"{site}:{tag}"
        entry = cache.get(key)

        if entry is None or entry["error"]:
            continue

        if effective_posts(entry) == 0:
            del cache[key]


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


# Shows the same text for both sites in one word, or both texts with the site names.
# "texts" is [danbooru text, e621 text]; an empty text means "no information from this site".
def join_by_site(texts):
    danbooru_text, e621_text = texts
    if danbooru_text == "" and e621_text == "":
        return ""
    if danbooru_text == e621_text:
        return danbooru_text
    if danbooru_text == "":
        return e621_text
    if e621_text == "":
        return danbooru_text
    return f"Danbooru: {danbooru_text}; e621: {e621_text}"


# Like join_by_site, but for lists of tags. A site without tags is not named.
def join_lists_by_site(danbooru_list, e621_list):
    parts = []
    if danbooru_list:
        parts.append("Danbooru: " + ", ".join(danbooru_list))
    if e621_list:
        parts.append("e621: " + ", ".join(e621_list))
    return "; ".join(parts)


# The tags that one of the two sites implies, each one once
def join_implications(danbooru, e621):
    implied = []
    for tag in danbooru["implies"] + e621["implies"]:
        if tag not in implied:
            implied.append(tag)
    return ", ".join(implied)


# The suggestions as text: "name (posts)"
def make_suggestion_text(result):
    return [f"{name} ({posts:,})" for name, posts in result["suggestions"]]


# The names of the table columns, in the order of a row (the page uses this list for its tables)
ROW_HEADERS = [
    "Tag", "Danbooru posts", "e621 posts", "Category", "Deprecated", "Implies", "Related tags", "Suggestions",
    "Reverse aliases", "Posts with previous tag", "Wiki", "Note",
]


# The links to the wiki pages of the tag on the sites that have the tag (as Markdown, the table shows them as links).
def make_wiki_links(tag, danbooru, e621):
    quoted = urllib.parse.quote(tag, safe="")
    links = []

    if danbooru["found"]:
        links.append(f"[Danbooru]({SITES['danbooru']}/wiki_pages/{quoted})")
    if e621["found"]:
        links.append(f"[e621]({SITES['e621']}/wiki_pages/show_or_new?title={quoted})")

    return " ".join(links)


# The number of posts with two tags as text
def make_pair_number(answer):
    if answer["error"]:
        return "error"
    if answer["posts"] is None:
        return "too many to count"
    if answer["capped"]:
        return f"{answer['posts']:,}+"
    return f"{answer['posts']:,}"


# The text for the column "Posts with previous tag", for example "blue_eyes: Danbooru 91,903; e621 0"
def make_pair_text(partner, combinations):
    if not combinations:
        return ""

    numbers = []
    for site, name in (("danbooru", "Danbooru"), ("e621", "e621")):
        if site in combinations:
            numbers.append(f"{name} {make_pair_number(combinations[site])}")

    return f"{partner}: " + "; ".join(numbers)


# Makes one row for the table (the order is ROW_HEADERS).
# "partner" is the tag before this tag in the prompt, "combinations" are the answers for the pair (see get_combinations).
def make_row(tag, danbooru, e621, partner="", combinations=None):
    remarks = [make_remark("Danbooru", danbooru), make_remark("e621", e621)]
    remarks = [remark for remark in remarks if remark != ""]

    # no posts on both sites: the model most likely does not know this tag
    no_posts = effective_posts(danbooru) == 0 and effective_posts(e621) == 0
    has_error = danbooru["error"] or e621["error"]
    if no_posts and not has_error:
        remarks.append("NOT KNOWN on both sites")

    # a tag is written with "_" between its words, so the number of "_" tells the number of words
    words = tag.count("_") + 1
    if words > MAX_TAG_WORDS:
        remarks.append(f"looks like a sentence ({words} words), split it into short tags with commas")

    category = join_by_site([danbooru["category"], e621["category"]])
    deprecated = "yes" if danbooru["deprecated"] else ""
    implies = join_implications(danbooru, e621)
    related = join_lists_by_site(danbooru["related"], e621["related"])
    suggestions = join_lists_by_site(make_suggestion_text(danbooru), make_suggestion_text(e621))
    reverse_aliases = join_lists_by_site(danbooru["reverse_aliases"], e621["reverse_aliases"])
    pair = make_pair_text(partner, combinations)
    wiki = make_wiki_links(tag, danbooru, e621)

    return [
        tag, effective_posts(danbooru), effective_posts(e621),
        category, deprecated, implies, related, suggestions,
        reverse_aliases, pair, wiki,
        "; ".join(remarks),
    ]


# The row of a Pony only tag (it is not looked up)
def make_pony_row(tag):
    return [tag, 0, 0, "", "", "", "", "", "", "", "", "Pony XL tag, not on the sites"]
