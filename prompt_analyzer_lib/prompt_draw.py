# Finds all tags that can appear in a Dynamic Prompts style prompt.
#
# A prompt like "{red|blue} hair, smile" can give different texts. For the tag check we need every tag
# that is possible, so every {a|b|c} is opened with ALL its choices (no random draw).
#
# This file needs no other extension. It reads the Dynamic Prompts syntax by itself.

import re


# Removes everything that never reaches the model: comments, extra networks, wildcards, variables.
def remove_non_text(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)    # /* ... */
    text = re.sub(r"(#|//)[^\n]*", "", text)                  # # ... and // ... until the end of the line
    text = re.sub(r"<[^<>\n]*>", "", text)                    # <lora:name:0.8>
    text = re.sub(r"__[^\s,{}|]+?__", "", text)               # __wildcard__
    text = re.sub(r"[$%]\{[^{}]*\}", "", text)                # ${variable=x} and %{...}
    return text


# Gives all choices of one group. "inner" is the text between { and }, for example "red|blue" or "2$$red|blue|green".
def all_choices(inner):
    inner = inner.strip()

    # {~a|b} and {@a|b} only say how to pick, the marker is not part of the text
    if inner.startswith("~") or inner.startswith("@"):
        inner = inner[1:]

    # is there a "$$" in front of the first "|" ? Then the part before it is a "how many" header
    pipe = inner.find("|")
    dollars = inner.find("$$")
    has_header = dollars != -1 and (pipe == -1 or dollars < pipe)

    body = inner
    if has_header:
        header, body = inner.split("$$", 1)

        # an optional second "$$" holds the separator, like "2$$ and $$a|b"
        first_part = body.split("|")[0]
        if "$$" in first_part:
            separator, body = body.split("$$", 1)

    return body.split("|")


# The most texts one piece of the prompt may give (protects against a huge number of combinations)
MAX_VARIANTS = 500

GROUP_PATTERN = re.compile(r"(?<![$%])\{([^{}]*)\}")


# Gives every text that one piece can become, one choice per group.
# "{red|blue} hair" gives "red hair" and "blue hair". The innermost group goes first, so {a|{b|c}} works.
def expand_piece(piece):
    match = GROUP_PATTERN.search(piece)
    if match is None:
        return [piece]

    variants = []
    for choice in all_choices(match.group(1)):
        text = piece[:match.start()] + choice + piece[match.end():]
        for variant in expand_piece(text):
            variants.append(variant)
            if len(variants) >= MAX_VARIANTS:
                return variants

    return variants


# Cuts a text at the commas that are not inside {...}, so "{a, b|c} hair" stays in one piece.
def split_pieces(text):
    pieces = []
    current = ""
    depth = 0

    for character in text:
        if character == "{":
            depth += 1
        elif character == "}" and depth > 0:
            depth -= 1

        if character == "," and depth == 0:
            pieces.append(current)
            current = ""
            continue

        current += character

    pieces.append(current)
    return pieces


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


# Checks that there are as many { as } . Gives a warning text, or "" if the numbers are equal.
# "name" is the name of the prompt for the text ("Prompt" or "Negative prompt").
def check_braces(text, name):
    text = remove_non_text(text)

    opening = text.count("{")
    closing = text.count("}")
    if opening == closing:
        return ""

    return f"{name}: {opening} x {{ but {closing} x }}"


# All tags that can appear in the prompt (every possible tag, each one once), and for every tag the tag
# that stands before it ("partner"). An empty prompt gives an empty list.
# Gives (list of tags, dictionary tag -> partner). A tag at the start has no partner.
# If the piece before has choices, the first choice counts (the choices are alternatives, not neighbors).
def collect_tags_with_partners(text):
    text = remove_non_text(text)

    # every piece between two commas is opened for itself, so "{red|blue} hair" gives "red hair" and "blue hair"
    # without making all combinations of the whole prompt
    tags = []
    partners = {}
    last_before = ""    # the last tag of the piece before (of its first choice)

    for piece in split_pieces(text):
        first_choice_tags = None

        for variant in expand_piece(piece):
            variant_tags = extract_tags(variant)
            if first_choice_tags is None:
                first_choice_tags = variant_tags

            for number, tag in enumerate(variant_tags):
                partner = variant_tags[number - 1] if number > 0 else last_before
                if tag not in tags:
                    tags.append(tag)
                    if partner != tag:
                        partners[tag] = partner

        if first_choice_tags:
            last_before = first_choice_tags[-1]

    return tags, partners


# Only the tags (see collect_tags_with_partners)
def collect_tags(text):
    tags, partners = collect_tags_with_partners(text)
    return tags
