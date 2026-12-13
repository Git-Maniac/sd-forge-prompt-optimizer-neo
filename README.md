# SD Forge Prompt Optimizer Neo

An extension for [sd-webui-forge-neo](https://github.com/Haoming02/sd-webui-forge-classic). It works alone, no other extension is needed.

It adds a **Prompt Optimizer** tab to the Extra Networks area of the txt2img and img2img pages (next to Lora, Checkpoints and so on). It reads the prompt and the negative prompt from the boxes of the page when you click a button, and helps to tune prompts for Pony XL and Illustrious XL:

- **Count tokens**: shows the CLIP tokens of every `BREAK` block (min / average / max over many draws) and marks blocks over 75 tokens, because the WebUI cuts those in the middle of the text. Dynamic Prompts choices like `{a|b|c}` are drawn many times, so the longest case is found.
- **Check tags**: looks up every tag of the prompt on Danbooru and e621 and shows the number of posts, aliases and tags that are not known. Only tag names are sent. Pony only tags (`score_*`, `source_*`, `rating_*`) are not on these sites and are marked. The tables are sorted from the most posts to the fewest; the choice **Sort tags by** (Danbooru posts or e621 posts) sorts them again without a new look up.

## How to use

1. Write the prompt and the negative prompt in txt2img or img2img as usual.
2. Open the tab **Prompt Optimizer** in the Extra Networks area. The prompt and the negative prompt boxes are shown at the top of the tab (this works with the compact prompt layout of the WebUI). The tab reads the text of these boxes, also if it is not generated yet.
3. Set **Number of draws** (default 200). It is how many times the `{a|b|c}` choices are drawn. A higher number finds rare tags and the longest case of a block, but needs more time.
4. Click **Count tokens** or **Check tags**. **Stop** ends a running tag check (the answers are saved to the cache every 10 tags).

### Count tokens

One table for the prompt and one for the negative prompt, one row per `BREAK` block:

| Column | Meaning |
|---|---|
| Block | the number of the block |
| Starts with | the first words of the block |
| Min tokens / Average / Max tokens | the tokens of the block over all draws |
| Status | `OK`, or `TOO LONG` with the biggest token count and the number of blocks the WebUI makes of it |

Above the tables stands how many blocks are too long and how many tags one drawn prompt has (min, average, max).

### Check tags

One table for the prompt and one for the negative prompt. Every tag that can appear in the prompt (all variants, each tag once) is one row, nothing is left out:

| Column | Meaning |
|---|---|
| Tag | the tag, written like on Danbooru (`long_hair`) |
| Danbooru posts / e621 posts | the number of posts of the tag, or of the tag that replaces it (alias) |
| Note | `alias of ...`, `not found`, `NOT KNOWN on both sites` (0 posts on both sites), `error (no answer)`, or the hint for a Pony only tag |

A tag with many posts is a tag the model knows well. A tag with few or no posts is a guess. The tables fill up while the tags are looked up.

## Settings

All settings are in **Settings -> Prompt Optimizer**:

- **Danbooru URL** and **e621 URL**: the addresses of the two sites (defaults `https://danbooru.donmai.us` and `https://e621.net`). Only the address of the site is needed, the extension adds the rest by itself. An empty address or one without `http://` or `https://` uses the default. Saved answers are kept per site name, not per address: after you change an address, use **Reset Tag Cache** if the new site gives other numbers.
- **Tag cache expires after (days, 0 = never)**: default 30. With 0 an answer never gets too old.
- **Reset Tag Cache**: deletes the cache file. All tags are asked again at the next **Check tags**.

## Tag cache

Every answer of Danbooru and e621 is saved in `cache/tag_cache.json`, so a tag is asked only once. Each saved answer has its own time and is asked again when it is older than the days set in the settings.

An answer with 0 posts (on Danbooru or on e621) is shown in the table but not kept in the cache, so that site is asked again every time (a tag that appears there later is found at once). The answer of the other site stays in the cache if it has posts. Failed questions (no internet, site down) are asked again, too.

## Install

Go to the `extensions` folder of the WebUI and run:

```
git clone https://github.com/Git-Maniac/sd-forge-prompt-optimizer-neo.git
```

Then restart the WebUI.
