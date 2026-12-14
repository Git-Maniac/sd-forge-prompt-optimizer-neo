# The "Prompt Optimizer" tab in the Extra Networks area of txt2img and img2img
# (next to Textual Inversion, Lora, Checkpoints, ... and "Prompts" of sd-forge-prompt-save-neo-v2).
#
# It reads the prompt and the negative prompt from the boxes of the page when a button is clicked,
# so the text you see in the boxes is the text that is measured (also if it is not generated yet).
#
#   - "Check tags"    looks up every tag on Danbooru and e621 and shows the number of posts
#
# The work is done by the files in the folder prompt_optimizer_lib:
#   prompt_draw.py   opens the {a|b|c} choices and finds the tags
#   tag_lookup.py    asks Danbooru and e621
# This file only builds the tab and connects the buttons. It does not change the generation.

import html

import gradio as gr
from prompt_optimizer_lib import prompt_draw, tag_lookup

from modules import script_callbacks, shared, ui_extra_networks
from modules.ui_extra_networks_user_metadata import UserMetadataEditor

TAG_HEADERS = tag_lookup.ROW_HEADERS
# the column "Wiki" holds links, so it is Markdown
TAG_DATATYPES = ["str", "number", "number", "str", "str", "str", "str", "str", "str", "str", "markdown", "str"]

# The two ways to sort the tag tables (both from the most posts to the fewest).
# The first one is the default. The names are the same as the column names.
SORT_CHOICES = ["Danbooru posts", "e621 posts"]


# ---------------------------------------------------------------------------
# Button "Check tags"
# ---------------------------------------------------------------------------

# Gives the setting "Tag cache expires after (days)". A broken or empty value gives the default.
def read_cache_days():
    value = getattr(shared.opts, "prompt_optimizer_cache_days", tag_lookup.CACHE_DAYS_DEFAULT)
    try:
        return float(value)
    except (TypeError, ValueError):
        return tag_lookup.CACHE_DAYS_DEFAULT


# Takes the two addresses from the settings (so a changed address is used at the next "Check tags")
def apply_site_urls():
    for site in tag_lookup.DEFAULT_SITE_URLS:
        url = getattr(shared.opts, f"prompt_optimizer_{site}_url", "")
        tag_lookup.set_site_url(site, url)


# Looks up one tag and gives its table row (the answers go into the cache)
# "partner" is the tag before this tag in the prompt ("" if there is none)
def make_tag_row(cache, tag, partner, max_age_days):
    if tag_lookup.is_pony_tag(tag):
        return tag_lookup.make_pony_row(tag)

    danbooru = tag_lookup.get_result(cache, "danbooru", tag, max_age_days)
    e621 = tag_lookup.get_result(cache, "e621", tag, max_age_days)

    # an answer with 0 posts is shown in the table, but not kept in the cache
    tag_lookup.drop_zero_posts(cache, tag)

    # a tag without posts on both sites: ask for similar tags (this is not saved in the cache)
    tag_lookup.add_suggestions(tag, danbooru, e621)

    # the posts that have this tag and the tag before it together
    results = {"danbooru": danbooru, "e621": e621}
    combinations = tag_lookup.get_combinations(cache, tag, partner, results, max_age_days)

    return tag_lookup.make_row(tag, danbooru, e621, partner, combinations)


# Puts the rows in order, from the most posts to the fewest.
# "sort_by" is one of SORT_CHOICES. The other site and then the name decide when the posts are equal.
def sort_rows(rows, sort_by):
    clean_rows = []
    for row in rows:
        # an empty table gives an empty row: skip it
        if not row[0]:
            continue
        clean_rows.append(row)

    if sort_by == "e621 posts":
        return sorted(clean_rows, key=lambda row: (-row[2], -row[1], row[0]))

    return sorted(clean_rows, key=lambda row: (-row[1], -row[2], row[0]))


# The orange progress bar as a small piece of HTML (Gradio 4.40 cannot show its own bar on one component only).
# The colors are written here, only once.
BAR_COLOR = "#f97316"
BAR_BACKGROUND = "rgba(128, 128, 128, 0.25)"
WARNING_COLOR = "#f97316"

def make_progress_bar(done, total, text):
    percent = round(100 * done / total)
    return (
        f'<div style="background:{BAR_BACKGROUND}; border-radius:6px; overflow:hidden;">'
        f'<div style="background:{BAR_COLOR}; width:{percent}%; padding:4px 8px; white-space:nowrap; color:white; min-width:fit-content;">'
        f"{html.escape(text)}</div></div>"
    )


# The warning for missing brackets as HTML (empty if all brackets are fine)
def make_bracket_warning(prompt, negative):
    texts = [prompt_draw.check_braces(prompt, "Prompt"), prompt_draw.check_braces(negative, "Negative prompt")]
    texts = [text for text in texts if text != ""]
    if not texts:
        return ""

    message = "Warning, brackets do not match (" + "; ".join(texts) + "). The {a|b|c} choices there are not opened, so some tags can be wrong."
    return f'<div style="color:{WARNING_COLOR}; margin-bottom:6px;">{html.escape(message)}</div>'


# This is a generator: every "yield" updates the page, so the bar and the tables fill up while the tags are looked up.
def check_tags_clicked(prompt, negative, sort_by):
    prompt_tags, prompt_partners = prompt_draw.collect_tags_with_partners(prompt)
    negative_tags, negative_partners = prompt_draw.collect_tags_with_partners(negative)

    warning = make_bracket_warning(prompt, negative)

    total = len(prompt_tags) + len(negative_tags)
    if total == 0:
        yield warning + "No tags found in the prompt and in the negative prompt.", make_table([], sort_by), make_table([], sort_by)
        return

    cache = tag_lookup.load_cache()
    max_age_days = read_cache_days()
    apply_site_urls()
    prompt_rows = []
    negative_rows = []
    done = 0

    for tag in prompt_tags:
        prompt_rows.append(make_tag_row(cache, tag, prompt_partners.get(tag, ""), max_age_days))
        done += 1
        bar = make_progress_bar(done, total, f"Checked {done} of {total} tags: {tag}")
        yield warning + bar, make_table(prompt_rows, sort_by), make_table(negative_rows, sort_by)

        # save every 10 tags, so a stop or a crash does not lose the answers
        if done % 10 == 0:
            tag_lookup.save_cache(cache)

    for tag in negative_tags:
        negative_rows.append(make_tag_row(cache, tag, negative_partners.get(tag, ""), max_age_days))
        done += 1
        bar = make_progress_bar(done, total, f"Checked {done} of {total} tags: {tag}")
        yield warning + bar, make_table(prompt_rows, sort_by), make_table(negative_rows, sort_by)

        if done % 10 == 0:
            tag_lookup.save_cache(cache)

    tag_lookup.save_cache(cache)
    message = f"Done: {len(prompt_tags)} tags in the prompt, {len(negative_tags)} in the negative prompt "
    message += "(all choices, each tag once)."
    yield warning + message, make_table(prompt_rows, sort_by), make_table(negative_rows, sort_by)


# The row colors (a soft background, so the text stays readable in the light and in the dark theme).
# The colors are written here, only once.
COLOR_GREEN = "background-color: rgba(34, 197, 94, 0.35)"     # posts on both sites
COLOR_YELLOW = "background-color: rgba(234, 179, 8, 0.35)"    # no posts on one site
COLOR_RED = "background-color: rgba(239, 68, 68, 0.35)"       # no posts on both sites


# Gives the style of one row (the same style for every cell of the row), or no style at all.
# "row" is a table row: [tag, Danbooru posts, e621 posts, note]
def pick_row_style(row):
    tag, danbooru_posts, e621_posts = row[0], row[1], row[2]
    note = row[-1]

    # a Pony only tag is not on the sites on purpose, so it gets no color
    # a failed look up says nothing about the tag either
    if tag_lookup.is_pony_tag(tag) or "error (no answer)" in note:
        return ""

    if danbooru_posts > 0 and e621_posts > 0:
        return COLOR_GREEN
    if danbooru_posts == 0 and e621_posts == 0:
        return COLOR_RED
    return COLOR_YELLOW


# Sorts the rows and gives them as a colored table (a pandas "Styler", which Gradio can show)
def make_table(rows, sort_by):
    import pandas as pd

    rows = sort_rows(rows, sort_by)
    frame = pd.DataFrame(rows, columns=TAG_HEADERS)

    def color_row(row):
        style = pick_row_style(list(row))
        return [style] * len(row)

    return frame.style.apply(color_row, axis=1)


# The "Sort by" choice was changed: sort both tables again (no new look up)
def sort_tables_clicked(sort_by, prompt_rows, negative_rows):
    return make_table(prompt_rows, sort_by), make_table(negative_rows, sort_by)


# ---------------------------------------------------------------------------
# The prompt boxes of the page
# ---------------------------------------------------------------------------

# The elem_ids of the boxes we need from the txt2img and img2img pages
WATCHED_IDS = ["txt2img_prompt", "txt2img_neg_prompt", "img2img_prompt", "img2img_neg_prompt"]

# elem_id -> box. Filled by on_after_component below.
prompt_boxes = {}


# Forge calls this for every box it creates: the ones we need are kept.
# (The page makes the prompt boxes before it makes the Extra Networks tabs, so they are there in time.)
def on_after_component(component, **kwargs):
    elem_id = kwargs.get("elem_id")
    if elem_id in WATCHED_IDS:
        prompt_boxes[elem_id] = component


script_callbacks.on_after_component(on_after_component)


# ---------------------------------------------------------------------------
# The tab
# ---------------------------------------------------------------------------

# Forge makes the content of an Extra Networks tab with this "editor" class (its create_ui runs inside the tab).
# We use it to build our own page. The cards and the edit dialog of the normal tabs are not needed.
class PromptOptimizerEditor(UserMetadataEditor):
    def create_ui(self):
        # the boxes of this page ("txt2img" or "img2img"); if one is missing (should not happen), the tab has its own box
        prompt_box = prompt_boxes.get(f"{self.tabname}_prompt")
        negative_box = prompt_boxes.get(f"{self.tabname}_neg_prompt")
        if prompt_box is None:
            prompt_box = gr.Textbox(label="Prompt", lines=4)
        if negative_box is None:
            negative_box = gr.Textbox(label="Negative prompt", lines=2)

        with gr.Row():
            check_button = gr.Button("Check tags", variant="primary")
            stop_button = gr.Button("Stop")

        tag_message = gr.HTML()
        sort_radio = gr.Radio(SORT_CHOICES, value=SORT_CHOICES[0], label="Sort tags by (most posts first)")
        gr.Markdown("**Prompt: tags**")
        prompt_tag_table = gr.Dataframe(headers=TAG_HEADERS, datatype=TAG_DATATYPES, type="array", interactive=False, wrap=True)
        gr.Markdown("**Negative prompt: tags**")
        negative_tag_table = gr.Dataframe(headers=TAG_HEADERS, datatype=TAG_DATATYPES, type="array", interactive=False, wrap=True)

        # the bar and the tables are all outputs of the check, and Gradio's own bar is switched off
        check_event = check_button.click(
            check_tags_clicked,
            inputs=[prompt_box, negative_box, sort_radio],
            outputs=[tag_message, prompt_tag_table, negative_tag_table],
            show_progress="hidden",
        )

        # a new choice sorts the tables that are already there
        sort_radio.change(
            sort_tables_clicked,
            inputs=[sort_radio, prompt_tag_table, negative_tag_table],
            outputs=[prompt_tag_table, negative_tag_table],
            show_progress="hidden",
        )

        # "Stop" ends the running tag check (the answers so far are already in the cache and in the tables)
        stop_button.click(fn=None, inputs=None, outputs=None, cancels=[check_event])

    # Forge calls this with the gallery; the tab has nothing to connect to it
    def setup_ui(self, gallery):
        pass


# The page itself. It has no cards, so most functions are empty.
class PromptOptimizerPage(ui_extra_networks.ExtraNetworksPage):
    def __init__(self):
        super().__init__("Prompt Optimizer")

        # Show the prompt and the negative prompt box at the top of this tab, like the tab "Prompts" does.
        # (Forge moves the two boxes into the tab when it is opened. This works with the compact prompt layout.)
        self.allow_prompt = True
        self.allow_negative_prompt = True

    def refresh(self):
        pass

    def list_items(self):
        return []

    def allowed_directories_for_previews(self):
        return []

    # no cards: the tab shows only the content of PromptOptimizerEditor
    def create_html(self, tabname, *, empty=False):
        return ""

    def create_user_metadata_editor(self, ui, tabname):
        return PromptOptimizerEditor(ui, tabname, self)


def on_before_ui():
    ui_extra_networks.register_page(PromptOptimizerPage())


script_callbacks.on_before_ui(on_before_ui)
