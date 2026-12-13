# The "Prompt Optimizer" tab in the Extra Networks area of txt2img and img2img
# (next to Textual Inversion, Lora, Checkpoints, ... and "Prompts" of sd-forge-prompt-save-neo-v2).
#
# It reads the prompt and the negative prompt from the boxes of the page when a button is clicked,
# so the text you see in the boxes is the text that is measured (also if it is not generated yet).
#
#   - "Count tokens"  shows how many tokens every BREAK block has (the limit is 75)
#   - "Check tags"    looks up every tag on Danbooru and e621 and shows the number of posts
#
# The work is done by the files in the folder prompt_optimizer_lib:
#   prompt_draw.py   draws the {a|b|c} choices and finds the blocks and the tags
#   token_count.py   counts the tokens
#   tag_lookup.py    asks Danbooru and e621
# This file only builds the tab and connects the buttons. It does not change the generation.

import gradio as gr
from prompt_optimizer_lib import prompt_draw, tag_lookup, token_count

from modules import script_callbacks, shared, ui_extra_networks
from modules.ui_extra_networks_user_metadata import UserMetadataEditor

# The number of draws is chosen with a slider. The numbers are written here, only once.
RUNS_MIN = 10
RUNS_MAX = 1000
RUNS_DEFAULT = 200

TOKEN_HEADERS = ["Block", "Starts with", "Min tokens", "Average", "Max tokens", "Status"]
TAG_HEADERS = ["Tag", "Danbooru posts", "e621 posts", "Note"]

# The two ways to sort the tag tables (both from the most posts to the fewest).
# The first one is the default. The names are the same as the column names.
SORT_CHOICES = ["Danbooru posts", "e621 posts"]


# ---------------------------------------------------------------------------
# Button "Count tokens"
# ---------------------------------------------------------------------------

# Measures one prompt. Gives (a short text for the page, the rows for the table).
def measure_prompt(name, text, runs):
    if text.strip() == "":
        return f"{name}: empty.", []

    draws = prompt_draw.draw_many(text, runs)
    rows = token_count.measure_blocks(draws)
    smallest, average, biggest = prompt_draw.count_tags_per_draw(draws)

    # how many blocks are too long?
    too_long = 0
    for row in rows:
        if row[4] > token_count.TOKEN_LIMIT:
            too_long += 1

    message = f"**{name}:** {len(rows)} blocks, {too_long} too long (limit {token_count.TOKEN_LIMIT} tokens). "
    message += f"Tags per prompt: min {smallest}, average {average:.1f}, max {biggest}."
    return message, rows


def count_tokens_clicked(prompt, negative, runs):
    runs = int(runs)
    prompt_message, prompt_rows = measure_prompt("Prompt", prompt, runs)
    negative_message, negative_rows = measure_prompt("Negative prompt", negative, runs)

    # two lines in one Markdown text: a blank line between them
    message = prompt_message + "\n\n" + negative_message
    return message, prompt_rows, negative_rows


# ---------------------------------------------------------------------------
# Button "Check tags"
# ---------------------------------------------------------------------------

# Gives all tags that can appear in a prompt (an empty prompt gives an empty list)
def get_tags(text, runs):
    if text.strip() == "":
        return []

    draws = prompt_draw.draw_many(text, runs)
    return prompt_draw.collect_tag_pool(draws)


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
def make_tag_row(cache, tag, max_age_days):
    if tag_lookup.is_pony_tag(tag):
        return tag_lookup.make_pony_row(tag)

    danbooru = tag_lookup.get_result(cache, "danbooru", tag, max_age_days)
    e621 = tag_lookup.get_result(cache, "e621", tag, max_age_days)

    # an answer with 0 posts is shown in the table, but not kept in the cache
    tag_lookup.drop_zero_posts(cache, tag)

    return tag_lookup.make_row(tag, danbooru, e621)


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


# The "Sort by" choice was changed: sort both tables again (no new look up)
def sort_tables_clicked(sort_by, prompt_rows, negative_rows):
    return sort_rows(prompt_rows, sort_by), sort_rows(negative_rows, sort_by)


# This is a generator: every "yield" updates the page, so the tables fill up while the tags are looked up.
def check_tags_clicked(prompt, negative, runs, sort_by):
    runs = int(runs)
    prompt_tags = get_tags(prompt, runs)
    negative_tags = get_tags(negative, runs)

    total = len(prompt_tags) + len(negative_tags)
    if total == 0:
        yield "No tags found in the prompt and in the negative prompt.", [], []
        return

    cache = tag_lookup.load_cache()
    max_age_days = read_cache_days()
    apply_site_urls()
    prompt_rows = []
    negative_rows = []
    done = 0

    for tag in prompt_tags:
        prompt_rows.append(make_tag_row(cache, tag, max_age_days))
        done += 1
        yield f"Checked {done} of {total} tags: {tag}", sort_rows(prompt_rows, sort_by), sort_rows(negative_rows, sort_by)

        # save every 10 tags, so a stop or a crash does not lose the answers
        if done % 10 == 0:
            tag_lookup.save_cache(cache)

    for tag in negative_tags:
        negative_rows.append(make_tag_row(cache, tag, max_age_days))
        done += 1
        yield f"Checked {done} of {total} tags: {tag}", sort_rows(prompt_rows, sort_by), sort_rows(negative_rows, sort_by)

        if done % 10 == 0:
            tag_lookup.save_cache(cache)

    tag_lookup.save_cache(cache)
    message = f"Done: {len(prompt_tags)} tags in the prompt, {len(negative_tags)} in the negative prompt "
    message += "(all variants, each tag once)."
    yield message, sort_rows(prompt_rows, sort_by), sort_rows(negative_rows, sort_by)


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

        runs_slider = gr.Slider(RUNS_MIN, RUNS_MAX, value=RUNS_DEFAULT, step=10, label="Number of draws (for {a|b|c} choices)")

        with gr.Row():
            count_button = gr.Button("Count tokens", variant="primary")
            check_button = gr.Button("Check tags", variant="primary")
            stop_button = gr.Button("Stop")

        sort_radio = gr.Radio(SORT_CHOICES, value=SORT_CHOICES[0], label="Sort tags by (most posts first)")

        gr.Markdown("Only tag names are sent to Danbooru and e621.")

        token_message = gr.Markdown()
        gr.Markdown("**Prompt: tokens per block**")
        prompt_token_table = gr.Dataframe(headers=TOKEN_HEADERS, interactive=False, wrap=True)
        gr.Markdown("**Negative prompt: tokens per block**")
        negative_token_table = gr.Dataframe(headers=TOKEN_HEADERS, interactive=False, wrap=True)

        tag_message = gr.Markdown()
        gr.Markdown("**Prompt: tags**")
        prompt_tag_table = gr.Dataframe(headers=TAG_HEADERS, datatype=["str", "number", "number", "str"], type="array", interactive=False, wrap=True)
        gr.Markdown("**Negative prompt: tags**")
        negative_tag_table = gr.Dataframe(headers=TAG_HEADERS, datatype=["str", "number", "number", "str"], type="array", interactive=False, wrap=True)

        count_button.click(
            count_tokens_clicked,
            inputs=[prompt_box, negative_box, runs_slider],
            outputs=[token_message, prompt_token_table, negative_token_table],
            show_progress="hidden",
        )

        check_event = check_button.click(
            check_tags_clicked,
            inputs=[prompt_box, negative_box, runs_slider, sort_radio],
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

        # "Stop" ends the running tag check (the answers so far are already in the cache)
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
