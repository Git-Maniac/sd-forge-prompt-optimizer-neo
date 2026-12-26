# The settings of this extension (Settings -> Prompt Optimizer).

import gradio as gr
from prompt_optimizer_lib import save_lists, tag_lookup

from modules import script_callbacks, shared

# The slider of the cache expiry goes from 0 (never) to this many days
CACHE_DAYS_MAX = 365

# The elem_id of the "Reset Tag Cache" button. Forge gives every setting the elem_id "setting_" + its key.
RESET_KEY = "prompt_optimizer_reset_cache"
RESET_ELEM_ID = "setting_" + RESET_KEY

# The text on the button. It is also the "value" of the option: Forge writes the value of an option into
# its component after the page is loaded, so an empty value would make the button text empty.
RESET_TEXT = "Reset Tag Cache"


# The small gray text under a setting. These two settings decide which questions are asked, so a tag that is already
# in the cache keeps its old answer. The text is written here, only once.
CACHE_HINT = 'A tag that is already in the cache keeps its old answer until it expires. Press "Reset Tag Cache" below to ask all tags again.'


# The button of the settings page. Settings normally have a label and a value, a button has only a text,
# so the label that Forge gives is not used.
def make_reset_button(**kwargs):
    return gr.Button(RESET_TEXT, elem_id=kwargs.get("elem_id"))


def on_ui_settings():
    section = ("prompt_optimizer", "Prompt Optimizer")

    # The order of the fields on the settings page is the order of the add_option calls below.

    # The addresses of the two sites (for example to use a mirror). The defaults are written in tag_lookup.py only.
    shared.opts.add_option(
        "prompt_optimizer_danbooru_url",
        shared.OptionInfo(tag_lookup.DEFAULT_SITE_URLS["danbooru"], "Danbooru URL", section=section),
    )
    shared.opts.add_option(
        "prompt_optimizer_e621_url",
        shared.OptionInfo(tag_lookup.DEFAULT_SITE_URLS["e621"], "e621 URL", section=section),
    )

    # The folder of the button "Save lists". The default is written in save_lists.py only.
    shared.opts.add_option(
        "prompt_optimizer_save_folder",
        shared.OptionInfo(save_lists.DEFAULT_SAVE_SETTING, 'Folder for "Save lists"', section=section).info(
            "full path, or relative to the extension folder; ~ = your user folder, variables like %USERPROFILE% work; empty = saved_lists"
        ),
    )

    # After this many days a saved Danbooru / e621 answer is asked again (0 = never).
    # The default is written in tag_lookup.py only.
    shared.opts.add_option(
        "prompt_optimizer_cache_days",
        shared.OptionInfo(
            tag_lookup.CACHE_DAYS_DEFAULT,
            "Tag cache expires after (days, 0 = never)",
            gr.Slider,
            {"minimum": 0, "maximum": CACHE_DAYS_MAX, "step": 1},
            section=section,
        ),
    )

    # The pair numbers need 1 or 2 extra questions for every tag (Danbooru is slow at this), so they can be switched off.
    # The default is written in tag_lookup.py only.
    shared.opts.add_option(
        "prompt_optimizer_pair_column",
        shared.OptionInfo(
            tag_lookup.PAIR_COLUMN_DEFAULT,
            'Look up "Posts with previous tag" (switch off to check faster; the column stays empty)',
            section=section,
        ),
    )

    # e621 allows only about 2 requests per second, so its two extra questions make the check slow.
    # The default is written in tag_lookup.py only.
    shared.opts.add_option(
        "prompt_optimizer_e621_extras",
        shared.OptionInfo(
            tag_lookup.E621_EXTRAS_DEFAULT,
            "Ask e621 for implications and reverse aliases (switch off to check faster)",
            section=section,
        ).info("Switched on later: " + CACHE_HINT),
    )

    # The limits of the table. The defaults are written in tag_lookup.py only (DEFAULT_LIMITS).
    # A changed limit works at the next "Check tags", without a new question to the sites.
    # (name of the limit, text on the settings page, lowest value, highest value, step)
    limit_settings = [
        ("max_tag_words", "Longest tag (words); a longer text is shown as a sentence", 1, 10, 1),
        ("max_related", "Related tags shown per site", 0, tag_lookup.FETCH_RELATED, 1),
        ("max_suggestions", "Suggestions shown per site", 0, tag_lookup.FETCH_SUGGESTIONS, 1),
        ("max_aliases", "Reverse aliases shown per site", 0, tag_lookup.FETCH_ALIASES, 1),
        ("min_related_similarity", "Related tags: lowest similarity (Danbooru only, 0 to 1)", 0, 1, 0.01),
        ("no_related_from_posts", "Skip related tags if the checked tag has this many posts or more (0 = no limit)", 0, 1000000, 10000),
        ("max_related_posts", "Hide related tags that have this many posts or more (0 = no limit)", 0, 5000000, 100000),
    ]
    for name, text, lowest, highest, step in limit_settings:
        option = shared.OptionInfo(
            tag_lookup.DEFAULT_LIMITS[name],
            text,
            gr.Slider,
            {"minimum": lowest, "maximum": highest, "step": step},
            section=section,
        )

        # a higher value needs related tags that were not asked for before (see tag_lookup.related_not_wanted)
        if name in ("no_related_from_posts", "max_related_posts"):
            option.info("Raised later: " + CACHE_HINT)

        shared.opts.add_option(f"prompt_optimizer_{name}", option)

    # The button deletes the cache file. It is not a setting, so nothing is saved for it.
    reset_option = shared.OptionInfo(RESET_TEXT, "", make_reset_button, section=section)
    reset_option.do_not_save = True
    shared.opts.add_option(RESET_KEY, reset_option)


# The button was clicked: delete the cache file and tell the user
def reset_cache_clicked():
    if tag_lookup.reset_cache():
        gr.Info("Prompt Optimizer: the tag cache was deleted.")
    else:
        gr.Info("Prompt Optimizer: there is no tag cache to delete.")


# Forge calls this for every box it creates. When the "Reset Tag Cache" button is made, its click is connected.
def on_after_component(component, **kwargs):
    if kwargs.get("elem_id") == RESET_ELEM_ID:
        component.click(fn=reset_cache_clicked, inputs=None, outputs=None, show_progress="hidden")


script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_after_component(on_after_component)
