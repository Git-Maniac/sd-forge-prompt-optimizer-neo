# Turns a Dynamic Prompts style prompt into plain prompts, so they can be measured.
#
# A prompt like "{red|blue} hair, BREAK, smile" can give different texts every time.
# To measure it we "draw" it many times: every {a|b|c} is replaced by one random choice.
# The functions here do that, cut the result into BREAK blocks and find the tags in it.
#
# This file needs no other extension. It reads the Dynamic Prompts syntax by itself.

import random
import re

# The same seed every time, so the same prompt always gives the same table (easier to compare)
DRAW_SEED = 12345


# Removes everything that never reaches the model: comments, extra networks, wildcards, variables.
def remove_non_text(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)    # /* ... */
    text = re.sub(r"(#|//)[^\n]*", "", text)                  # # ... and // ... until the end of the line
    text = re.sub(r"<[^<>\n]*>", "", text)                    # <lora:name:0.8>
    text = re.sub(r"__[^\s,{}|]+?__", "", text)               # __wildcard__
    text = re.sub(r"[$%]\{[^{}]*\}", "", text)                # ${variable=x} and %{...}
    return text


# Reads the number in front of "$$": "2" gives 2, "2-3" gives a random number from 2 to 3, "" gives 1.
def read_choice_count(header, rng, available):
    numbers = re.findall(r"\d+", header)
    if not numbers:
        return 1

    low = int(numbers[0])
    high = int(numbers[-1])
    count = rng.randint(min(low, high), max(low, high))

    # we can not take more choices than there are
    return min(count, available)


# Picks the text for one group. "inner" is the text between { and }, for example "red|blue" or "2$$red|blue|green".
def pick_from_choice(inner, rng):
    inner = inner.strip()

    # {~a|b} and {@a|b} only say how to pick, the marker is not part of the text
    if inner.startswith("~") or inner.startswith("@"):
        inner = inner[1:]

    # is there a "$$" in front of the first "|" ? Then the part before it is a "how many" header
    pipe = inner.find("|")
    dollars = inner.find("$$")
    has_header = dollars != -1 and (pipe == -1 or dollars < pipe)

    header = ""
    separator = ", "
    body = inner
    if has_header:
        header, body = inner.split("$$", 1)

        # an optional second "$$" holds the separator, like "2$$ and $$a|b"
        first_part = body.split("|")[0]
        if "$$" in first_part:
            separator, body = body.split("$$", 1)

    choices = body.split("|")
    count = read_choice_count(header, rng, len(choices))
    picked = rng.sample(choices, count)
    return separator.join(picked)


# Replaces every {a|b|c} by one random choice. The innermost group goes first, so {a|{b|c}} works.
def resolve_choices(text, rng):
    pattern = re.compile(r"(?<![$%])\{([^{}]*)\}")

    # the counter only protects against an endless loop
    for _ in range(10000):
        match = pattern.search(text)
        if match is None:
            break
        picked = pick_from_choice(match.group(1), rng)
        text = text[:match.start()] + picked + text[match.end():]

    return text


# Draws the prompt "runs" times. Gives a list of plain texts.
def draw_many(text, runs):
    rng = random.Random(DRAW_SEED)
    text = remove_non_text(text)

    draws = []
    for _ in range(runs):
        draws.append(resolve_choices(text, rng))
    return draws


# Cuts a drawn text into its BREAK blocks. Gives a list of texts (without the word BREAK).
def split_blocks(drawn_text):
    blocks = re.split(r"\bBREAK\b", drawn_text)

    cleaned = []
    for block in blocks:
        cleaned.append(block.strip())
    return cleaned


# Finds the tags in a drawn text. Gives a list of unique tags, written like on Danbooru ("long_hair").
def extract_tags(drawn_text):
    # new lines and double spaces become one space
    text = re.sub(r"\s+", " ", drawn_text)

    # escaped brackets belong to the tag (for example "name \(series\)"), so hide them for a moment
    text = text.replace("\\(", "\x01").replace("\\)", "\x02")
    text = text.replace("\\[", "\x03").replace("\\]", "\x04")

    # weights like ":1.2" are not part of the tag, BREAK and AND only separate
    text = re.sub(r":\s*-?\d+(?:\.\d+)?", "", text)
    text = re.sub(r"\bBREAK\b|\bAND\b", ",", text)

    # brackets and | separate tags like a comma does
    text = re.sub(r"[{}()\[\]|]", ",", text)

    tags = []
    for part in text.split(","):
        part = part.replace("\x01", "(").replace("\x02", ")")
        part = part.replace("\x03", "[").replace("\x04", "]")
        part = re.sub(r"\s+", " ", part).strip().lower()

        # skip empty parts and parts without a letter (like "1" or "...")
        if not re.search(r"[a-z]", part):
            continue

        tag = part.replace(" ", "_")
        if tag not in tags:
            tags.append(tag)

    return tags


# All tags that can appear in the prompt (every tag of every draw, each one once).
def collect_tag_pool(draws):
    pool = []
    seen = set()

    for drawn_text in draws:
        for tag in extract_tags(drawn_text):
            if tag in seen:
                continue
            seen.add(tag)
            pool.append(tag)

    return pool


# How many tags one drawn prompt has: gives (smallest, average, biggest).
def count_tags_per_draw(draws):
    counts = []
    for drawn_text in draws:
        counts.append(len(extract_tags(drawn_text)))

    return min(counts), sum(counts) / len(counts), max(counts)
