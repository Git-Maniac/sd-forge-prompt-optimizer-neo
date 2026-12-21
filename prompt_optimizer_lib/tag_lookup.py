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
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

# A neutral name for the requests. The sites ask for one.
USER_AGENT = "prompt-optimizer-neo/1.0"

# The shortest time in seconds between the starts of two requests to the same site (the sites have rate limits:
# e621 allows about 2 requests per second, Danbooru about 10). Several tags are asked at the same time, so all
# requests to one site go through wait_for_turn(), which keeps this distance for all of them together.
# The two sites are independent, so each one has its own value.
REQUEST_INTERVAL = {"danbooru": 0.15, "e621": 0.6}

# How many tags are looked up at the same time. The rate limit above is kept anyway, so this only makes sure
# that the waiting time of one tag is used for the next tags.
MAX_PARALLEL_TAGS = 4

# After how many days a saved answer is asked again (the post counts change slowly).
# This is the default of the setting "Tag cache expires after (days)". The only place where the number is written.
CACHE_DAYS_DEFAULT = 30

# The default of the setting "Look up posts with the previous tag" (the column "Posts with previous tag").
# The only place where the default is written.
PAIR_COLUMN_DEFAULT = True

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

# The highest values of the sliders for the related tags, the reverse aliases and the suggestions (the related tags are
# the number that can be shown, see RELATED_CANDIDATES for the number that is saved). The reverse aliases and the
# suggestions are asked for and saved in the cache with this number: the limits below only cut the lists when they are
# shown, so a changed limit works at once, without a new question (more than this is not saved, so it could not be shown).
FETCH_RELATED = 10
FETCH_ALIASES = 10
FETCH_SUGGESTIONS = 10

# How many related tags are kept per site (with their posts). More than FETCH_RELATED, because the list is cut again when it
# is shown (no weak connections, no tags with very many posts), and the tags that are left should still fill the list.
# 25 because e621 gives at most about 24 names per tag, so the whole list is kept (measured with 30 tags: with 20 about
# 0.8 tags per tag were lost). Danbooru is asked for 20 (its list is sorted by similarity, so more would not add tags
# above the lowest similarity).
RELATED_CANDIDATES = 25


# The limits of the table. These are the defaults of the settings (Settings -> Prompt Optimizer), set_limit() changes them.
# The only place where the defaults are written (the three list limits start at their maximum). The meaning of every limit:
#   max_tag_words           a "tag" with more words than this is most likely a sentence (real tags are short, like "large_breasts")
#   max_related             how many related tags are shown for one site (more would make the table too wide)
#   max_suggestions         how many suggestions are shown for one site
#   max_aliases             how many reverse aliases are shown for one site
#   no_related_from_posts   from this number of posts on, a tag gets no related tags: a tag on so many posts (like "solo")
#                           is related to the most common tags of the whole site, which says nothing (0 = never skip)
#   max_related_posts       a related tag with this many posts or more is left out (0 = never). Its own limit, because a related
#                           tag is much more common than a tag of the prompt: in a test on both sites, 1000000 left out nearly
#                           all general tags (like female, solo, hair_ornament) and kept the useful ones (like choker, drill_hair)
#   min_related_similarity  Danbooru gives every related tag a similarity from 0 to 1 (cosine). A tag below this number
#                           is only a weak connection (it often appears with the tag, but means something else).
#                           e621 gives no such number, so this is only used for Danbooru.
DEFAULT_LIMITS = {
    "max_tag_words": 5,
    "max_related": FETCH_RELATED,
    "max_suggestions": FETCH_SUGGESTIONS,
    "max_aliases": FETCH_ALIASES,
    "no_related_from_posts": 100000,
    "max_related_posts": 1000000,
    "min_related_similarity": 0.12,
}

# The limits that are used now. They start as the defaults.
LIMITS = dict(DEFAULT_LIMITS)

# Sets one limit (from the settings). A broken or negative value gives the default.
def set_limit(name, value):
    default = DEFAULT_LIMITS[name]

    try:
        number = float(value)
    except (TypeError, ValueError):
        number = -1

    if number < 0:
        number = default

    # the counts are whole numbers, only the similarity has decimals
    LIMITS[name] = int(number) if isinstance(default, int) else number


# The default of the setting "Ask e621 for implications and reverse aliases". e621 allows only about 2 requests per
# second, so these two extra questions (one request each) make e621 the slow site. The only place where the default is written.
E621_EXTRAS_DEFAULT = True

# True if e621 is asked for the extras. set_e621_extras() changes it (from the settings).
e621_extras = E621_EXTRAS_DEFAULT


def set_e621_extras(value):
    global e621_extras
    e621_extras = bool(value)


# The number of the tag categories of the two sites (the sites send numbers, we show names)
DANBOORU_CATEGORIES = {0: "general", 1: "artist", 3: "copyright", 4: "character", 5: "meta"}
E621_CATEGORIES = {0: "general", 1: "artist", 3: "copyright", 4: "character", 5: "species", 6: "invalid", 7: "meta", 8: "lore"}
CATEGORY_NAMES = {"danbooru": DANBOORU_CATEGORIES, "e621": E621_CATEGORIES}

# Saved answers of an older version have not the newer fields (category, ...). With this number
# they are asked again once. Change the number when the fields of an answer change.
RESULT_VERSION = 10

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

# The time (monotonic clock) when the next request to a site may start. Only wait_for_turn() changes this.
next_request_time = {site: 0.0 for site in DEFAULT_SITE_URLS}
request_lock = threading.Lock()


# Waits until it is the turn of the caller for a request to this site. Every caller gets its own place in line,
# so also with many tags at the same time the requests to a site keep the distance REQUEST_INTERVAL.
def wait_for_turn(site):
    # the place in line is taken inside the lock, the waiting is done outside (so the others can take their place)
    with request_lock:
        now = time.monotonic()
        start = max(now, next_request_time[site])
        next_request_time[site] = start + REQUEST_INTERVAL[site]

    if start > now:
        time.sleep(start - now)


# Gives the name of the site ("danbooru" or "e621") that an address belongs to, or None
def site_of_url(url):
    for site, base in SITES.items():
        if url.startswith(base):
            return site
    return None


# Asks a site and gives the answer as Python data. Tries up to 4 times.
def ask_site(url):
    last_error = None
    site = site_of_url(url)

    for attempt in range(1, 5):
        # wait for the turn before every try (also a new try is a request)
        if site is not None:
            wait_for_turn(site)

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


# Runs one question for both sites at the same time and gives the answers: {"danbooru": ..., "e621": ...}.
# "function" gets the site name as its first argument, then the "arguments".
# Each site keeps its own request distance (see wait_for_turn), so the two sites do not wait for each other.
def ask_both_sites(function, *arguments):
    with ThreadPoolExecutor(max_workers=len(SITES)) as pool:
        futures = {site: pool.submit(function, site, *arguments) for site in SITES}
        return {site: future.result() for site, future in futures.items()}


# Gives the entry of a tag (a dictionary with "post_count", "category", ...), or None if the site does not have this tag.
def get_tag_info(site, tag):
    # without a * in the name, "name_matches" gives only the tag itself
    answer = ask_site(make_url(site, "tags", {"search[name_matches]": tag, "limit": 20}))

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

    for item in answer:
        if item.get("status") == "active" and item.get("consequent_name"):
            return item["consequent_name"]
    return None


# Gives the tags that this tag implies (a tag that is always added with it). The list can be empty.
def get_implications(site, tag):
    answer = ask_site(make_url(site, "tag_implications", {"search[antecedent_name]": tag, "limit": 20}))

    implied = []
    for item in answer:
        if item.get("status") == "active" and item.get("consequent_name"):
            implied.append(item["consequent_name"])
    return implied


# Gives the posts of several tags of one site as a dictionary {name: posts}. One question for all of them.
def get_post_counts(site, names):
    if not names:
        return {}
    answer = ask_site(make_url(site, "tags", {"search[name]": ",".join(names), "limit": 100}))
    return {entry["name"]: int(entry.get("post_count", 0)) for entry in answer if entry.get("name")}


# Gives the tags that often come with this tag, the best first, as [name, similarity, posts].
# e621 gives no similarity (None). "posts" is the number of posts of the related tag on this site (None if not known).
# All are kept (up to RELATED_CANDIDATES), the limits are used when the row is made (see visible_related).
# Danbooru: an extra question (it gives the posts of the related tags, too).
# e621: the names are already in the entry of the tag (a text like "hair 300 female 251", the number is no post count),
# so the posts of the names come from one more question.
def get_related(site, tag, item):
    related = []

    if site == "danbooru":
        answer = ask_site(make_url(site, "related_tag", {"query": tag, "limit": 20, "order": "Cosine"}))

        for entry in answer.get("related_tags", []):
            related_tag = entry.get("tag", {})
            # the tag itself is in the list, and only normal tags (category 0) are interesting
            if related_tag.get("name") == tag or related_tag.get("category") != 0:
                continue

            related.append([related_tag["name"], entry.get("cosine_similarity", 0), related_tag.get("post_count")])
    else:
        # the text is "name count name count ...". A tag without related tags has the text "[]" (an empty list as text),
        # which is not a tag name.
        words = str(item.get("related_tags") or "").split()
        names = []
        for name in words[0::2]:
            if name != tag and name != "[]":
                names.append(name)
        names = names[:RELATED_CANDIDATES]

        # the posts are only needed to skip very common tags (see visible_related), so the question is only asked if the
        # limit is on. If it fails, the names are kept without posts (and are not skipped).
        posts_of = {}
        if LIMITS["max_related_posts"] > 0:
            posts_of = try_extra(get_post_counts, {}, site, names)
        for name in names:
            related.append([name, None, posts_of.get(name)])

    return related[:RELATED_CANDIDATES]


# Gives the names that are replaced by this tag (other spellings that lead to it). The list can be empty.
def get_reverse_aliases(site, tag):
    answer = ask_site(make_url(site, "tag_aliases", {"search[consequent_name]": tag, "limit": 20}))

    names = []
    for item in answer:
        if item.get("status") == "active" and item.get("antecedent_name"):
            names.append(item["antecedent_name"])
    return names[:FETCH_ALIASES]


# Gives tags that look like a (misspelled or incomplete) tag, with their posts: [(name, posts), ...]
def get_suggestions(site, tag):
    if site == "danbooru":
        url = make_url(site, "autocomplete", {"search[query]": tag, "search[type]": "tag_query", "limit": 10})
        name_key = "value"
    else:
        url = make_url(site, "tags/autocomplete", {"search[name_matches]": tag})
        name_key = "name"

    answer = ask_site(url)

    suggestions = []
    for item in answer:
        name = item.get(name_key)
        posts = int(item.get("post_count", 0))
        if name and name != tag and posts > 0:
            suggestions.append((name, posts))
    return suggestions[:FETCH_SUGGESTIONS]


# Runs a question for the extra information. If it fails, the default is given:
# a missing extra (like the related tags) must not make the whole answer an "error".
def try_extra(function, default, *arguments):
    try:
        return function(*arguments)
    except Exception as error:
        print(f"[Prompt Optimizer] extra lookup failed ({function.__name__}): {error}")
        return default


# Like try_extra, but the site comes first (so ask_both_sites can call it)
def try_extra_for_site(site, function, default, *arguments):
    return try_extra(function, default, site, *arguments)


# Looks up one tag on one site. Gives a small dictionary:
#   found       True if the site has this tag
#   posts       its number of posts
#   alias       the tag that replaces it (or None)
#   alias_posts the number of posts of that tag
#   category    the category of the tag as a name ("general", "artist", ...), or ""
#   deprecated  True if the site says the tag should not be used any more (only Danbooru says this)
#   implies     the tags that this tag implies (a list)
#   related     the tags that often come with it (a list of [name, similarity, posts]); shown with visible_related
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

            # the extras that need a request of their own: not for e621 if the setting is off
            # (a tag saved without them gets them when its cache entry is asked again, or after "Reset Tag Cache")
            ask_extras = site != "e621" or e621_extras

            # the extras only for a tag that exists
            if ask_extras:
                result["implies"] = try_extra(get_implications, [], site, tag)

            # no question for a tag that gets no related tags anyway (see visible_related): this saves a request for
            # the very common tags. If the limit is raised later, such a tag gets its related tags when its cache entry
            # is asked again (it expires, or use "Reset Tag Cache").
            if not related_not_wanted(result):
                result["related"] = try_extra(get_related, [], site, tag, item)
            if ask_extras:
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
    if tag.count("_") + 1 > LIMITS["max_tag_words"]:
        return

    answers = ask_both_sites(try_extra_for_site, get_suggestions, [], tag)
    danbooru["suggestions"] = answers["danbooru"]
    e621["suggestions"] = answers["e621"]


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
    except Exception as error:
        print(f"[Prompt Optimizer] pair lookup failed at {site} / {tags}: {error}")
        result["error"] = True

    return result


# Gives the pair answers for one tag and the tag before it, and the new answers for the cache:
# (combinations, new_entries). "combinations" is {"danbooru": answer, "e621": answer}.
# A site is only asked if it has both tags with posts. "results_by_tag" has the answers of all tags of this check
# ({tag: {"danbooru": result, "e621": result}}), so the partner is known without the cache.
# This function does NOT write to the cache (it runs in a thread): the caller puts "new_entries" into the cache.
# The two tags are sorted for the key, so "a + b" and "b + a" are one entry.
def look_up_pair(cache, tag, partner, results_by_tag, max_age_days):
    combinations = {}
    new_entries = {}

    # a tag that was not looked up (a Pony tag, or a tag that is not in this check) has no pair
    if not partner or is_pony_tag(tag) or is_pony_tag(partner):
        return combinations, new_entries
    if tag not in results_by_tag or partner not in results_by_tag:
        return combinations, new_entries

    first, second = sorted([tag, partner])

    # first find out which sites must be asked (and keep the fresh answers of the cache)
    sites_to_ask = []
    for site in SITES:
        own_result = results_by_tag[tag][site]
        partner_result = results_by_tag[partner][site]

        # both tags must exist on the site, otherwise the number is 0 and a question is a waste
        if not own_result["found"] or own_result["posts"] == 0:
            continue
        if not partner_result["found"] or partner_result["posts"] == 0:
            continue

        entry = cache.get(f"{COMBO_PREFIX}{site}|{first}|{second}")
        if entry is not None and is_fresh(entry, max_age_days):
            combinations[site] = entry
        else:
            sites_to_ask.append(site)

    # then ask these sites at the same time
    if sites_to_ask:
        with ThreadPoolExecutor(max_workers=len(sites_to_ask)) as pool:
            futures = {site: pool.submit(look_up_combination, site, first, second) for site in sites_to_ask}
            for site, future in futures.items():
                entry = future.result()
                new_entries[f"{COMBO_PREFIX}{site}|{first}|{second}"] = entry
                combinations[site] = entry

    return combinations, new_entries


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
# This function only READS the cache (it runs in a thread); the caller saves the answer with store_results.
def get_result(cache, site, tag, max_age_days):
    entry = cache.get(f"{site}:{tag}")

    if entry is not None and is_fresh(entry, max_age_days):
        return entry

    return look_up_on_site(site, tag)


# Looks up one tag on both sites (at the same time) and, if it has no posts on both sites, asks for suggestions.
# Gives {"danbooru": result, "e621": result}. Runs in a thread, so it only READS the cache. The caller puts the answers
# into the cache with store_results. (Only one thread, the one of the page, writes to the cache, so nothing gets mixed up.)
def look_up_tag(cache, tag, max_age_days):
    results = ask_both_sites(lambda site: get_result(cache, site, tag, max_age_days))

    # a tag without posts on both sites: ask for similar tags (this is not saved in the cache)
    add_suggestions(tag, results["danbooru"], results["e621"])
    return results


# Puts the answers of one tag into the cache. An answer with 0 posts is shown in the table, but not kept
# (see drop_zero_posts). Only the page (one thread) calls this.
def store_results(cache, tag, results):
    for site in SITES:
        cache[f"{site}:{tag}"] = results[site]

    drop_zero_posts(cache, tag)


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
    # a tag that a site replaces by another one is not "not found": the new name is in the column "Aliases"
    if result["alias"]:
        return ""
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
    return [f"{name} ({posts:,})" for name, posts in result["suggestions"][:LIMITS["max_suggestions"]]]


# True if a tag gets no related tags: a meta tag (like "highres") or a tag with very many posts.
def related_not_wanted(result):
    if result["category"] == "meta":
        return True

    limit_posts = LIMITS["no_related_from_posts"]
    return limit_posts > 0 and result["posts"] >= limit_posts


# The related tags of one site that are shown (names only), cut by the limits:
# none for a tag where related_not_wanted is True, no weak connections, no tags with very many posts (a related
# tag like "female" or "solo" says nothing), not too many.
def visible_related(result):
    if related_not_wanted(result):
        return []

    names = []
    limit_posts = LIMITS["max_related_posts"]
    for name, similarity, *rest in result["related"]:
        posts = rest[0] if rest else None
        # "[]" is no tag (e621 gives it for a tag without related tags; older cache entries can still have it)
        if name == "[]":
            continue
        # a tag with very many posts is skipped (its own limit, see DEFAULT_LIMITS). Posts that are not known are kept.
        if limit_posts > 0 and posts is not None and posts >= limit_posts:
            continue
        # e621 has no similarity (None), so its tags are not cut by it
        if similarity is not None and similarity < LIMITS["min_related_similarity"]:
            continue
        names.append(name)

    return names[:LIMITS["max_related"]]


# The names of the table columns, in the order of a row (the page uses this list for its tables)
ROW_HEADERS = [
    "Tag", "Danbooru posts", "e621 posts", "Category", "Aliases", "Reverse aliases", "Implies", "Related tags",
    "Posts with previous tag", "Suggestions", "Deprecated", "Wiki", "Note",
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
# "partner" is the tag before this tag in the prompt, "combinations" are the answers for the pair (see look_up_pair).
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
    if words > LIMITS["max_tag_words"]:
        remarks.append(f"looks like a sentence ({words} words), split it into short tags with commas")

    category = join_by_site([danbooru["category"], e621["category"]])
    # the names of the sites that call the tag deprecated (e621 has no such flag at the moment, but its answer
    # is read in the same way, so it would be named, too)
    deprecated_sites = []
    if danbooru["deprecated"]:
        deprecated_sites.append("Danbooru")
    if e621["deprecated"]:
        deprecated_sites.append("e621")
    deprecated = ", ".join(deprecated_sites)
    implies = join_implications(danbooru, e621)
    related = join_lists_by_site(visible_related(danbooru), visible_related(e621))
    suggestions = join_lists_by_site(make_suggestion_text(danbooru), make_suggestion_text(e621))
    # the tag that replaces this tag (only a tag that does not exist on the site has one)
    aliases = join_by_site([danbooru["alias"] or "", e621["alias"] or ""])
    reverse_aliases = join_lists_by_site(danbooru["reverse_aliases"][:LIMITS["max_aliases"]], e621["reverse_aliases"][:LIMITS["max_aliases"]])
    pair = make_pair_text(partner, combinations)
    wiki = make_wiki_links(tag, danbooru, e621)

    return [
        tag, effective_posts(danbooru), effective_posts(e621),
        category, aliases, reverse_aliases, implies, related,
        pair, suggestions, deprecated, wiki,
        "; ".join(remarks),
    ]


# The row of a Pony only tag (it is not looked up)
def make_pony_row(tag):
    return [tag, 0, 0, "", "", "", "", "", "", "", "", "", "Pony XL tag, not on the sites"]
