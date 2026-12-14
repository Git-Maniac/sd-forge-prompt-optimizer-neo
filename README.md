# SD Forge Prompt Optimizer Neo

An extension for [sd-webui-forge-neo](https://github.com/Haoming02/sd-webui-forge-classic). It works alone, no other extension is needed.

It adds a **Prompt Optimizer** tab to the Extra Networks area of the txt2img and img2img pages (next to Lora, Checkpoints and so on). It reads the prompt and the negative prompt from the boxes of the page when you click the button, and helps to tune prompts for Pony XL and Illustrious XL:

- **Check tags**: looks up every tag of the prompt and the negative prompt on Danbooru and e621 and shows the number of posts, aliases and tags that are not known. Only tag names are sent. Pony only tags (`score_*`, `source_*`, `rating_*`) are not on these sites and are marked. The rows are colored (green, yellow, red) and sorted from the most posts to the fewest.

## How to use

1. Write the prompt and the negative prompt in txt2img or img2img as usual.
2. Open the tab **Prompt Optimizer** in the Extra Networks area. The prompt and the negative prompt boxes are shown at the top of the tab (this works with the compact prompt layout of the WebUI). The tab reads the text of these boxes, also if it is not generated yet.
3. Click **Check tags**. An orange bar shows "Checked x of y tags" while the tags are looked up. **Stop** ends a running check (the answers so far stay in the tables, and they are saved to the cache every 10 tags).
4. **Sort tags by** (Danbooru posts or e621 posts) sorts the tables again, without a new look up.

### Check tags

One table for the prompt and one for the negative prompt. Every tag that can appear in the prompt is one row, nothing is left out:

| Column | Meaning |
|---|---|
| Tag | the tag, written like on Danbooru (`long_hair`) |
| Danbooru posts / e621 posts | the number of posts of the tag, or of the tag that replaces it (alias) |
| Category | `general`, `artist`, `copyright`, `character` or `meta` (e621 also `species`, `invalid`, `lore`). If the two sites differ, both are named. A tag of the category `artist` or `character` makes the model draw that artist or character. |
| Deprecated | `yes` if Danbooru says the tag should not be used any more (e621 has no such flag) |
| Implies | tags that are added automatically with this tag (for example `cat_ears` implies `animal_ears`) |
| Related tags | tags that often come with it: up to 5 per site (Danbooru: normal tags with the best match, e621: the list of the site) |
| Suggestions | only for a tag with no posts on both sites: similar tags that exist, with their posts, up to 3 per site (finds typos like `large_breast`) |
| Reverse aliases | other spellings that lead to this tag (`1girls` leads to `1girl`), up to 5 per site |
| Posts with previous tag | how many posts have this tag **and** the tag before it in the prompt together, for example `cat_ears: Danbooru 91,903; e621 0`. It shows if two tags are used together at all. `too many to count` means the site can not count a very common pair, `123+` means the site only counts up to a limit. Only asked on a site that has both tags. |
| Wiki | links to the wiki page of the tag on the sites that have it (the explanation of the tag) |
| Note | `alias of ...`, `not found`, `NOT KNOWN on both sites` (0 posts on both sites), `error (no answer)`, `looks like a sentence`, or the hint for a Pony only tag |

**Colors of the rows:**

| Color | Meaning |
|---|---|
| Green | posts on both sites |
| Yellow | no posts on one of the two sites |
| Red | no posts on both sites |
| none | Pony only tags and failed look ups (they say nothing about the tag) |

A tag with many posts is a tag the model knows well. A tag with few or no posts is a guess. The tables fill up while the tags are looked up. Every tag that exists needs a few more questions (implications, related tags, reverse aliases, the pair), so a check takes longer. Saved answers of an older version are asked again once.

**What is read from the prompt:**

- Tags are cut at commas (and at `BREAK`, `AND`, `|` and brackets). Weights like `:1.2` are removed.
- Comments (`# ...`, `// ...`, `/* ... */`), extra networks (`<lora:...>`), wildcards (`__name__`) and variables (`${...}`) are ignored.
- Dynamic Prompts choices `{a|b|c}` are opened with **all** their choices (no random draw): `{red|blue} hair` gives `red_hair` and `blue_hair`, `bold{|er|ing}` gives `bold`, `bolder` and `bolding`. Groups inside groups work, too. One piece between two commas gives at most 500 variants.
- If there are not as many `{` as `}`, a warning in orange is shown above the bar. The check goes on, but the choices there are not opened, so some tags can be wrong.
- A "tag" with more than 5 words (`MAX_TAG_WORDS` in `prompt_optimizer_lib/tag_lookup.py`) is most likely a sentence. It gets the note `looks like a sentence`. Danbooru and e621 know only short tags, so write tags separated by commas.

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
