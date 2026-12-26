# SD Forge Prompt Optimizer Neo

An extension for [sd-webui-forge-neo](https://github.com/Haoming02/sd-webui-forge-classic). It works alone, no other extension is needed.

It adds a **Prompt Optimizer** tab to the Extra Networks area of the txt2img and img2img pages (next to Lora, Checkpoints and so on). It reads the prompt and the negative prompt from the boxes of the page when you click the button, and helps to tune prompts for Pony XL and Illustrious XL:

- **Check tags**: looks up every tag of the prompt and the negative prompt on Danbooru and e621 and shows the number of posts, aliases and tags that are not known. Only tag names are sent. Pony only tags (`score_*`, `source_*`, `rating_*`) are not on these sites and are marked. The rows are colored (green, yellow, red) and sorted from the most posts to the fewest (Pony only tags always come last, after the unknown tags with 0 posts).

## How to use

1. Write the prompt and the negative prompt in txt2img or img2img as usual.
2. Open the tab **Prompt Optimizer** in the Extra Networks area. The prompt and the negative prompt boxes are shown at the top of the tab (this works with the compact prompt layout of the WebUI). The tab reads the text of these boxes, also if it is not generated yet.
3. Click **Check tags**. An orange bar shows "Checked x of y tags" while the tags are looked up, then "Checked x of y pairs" for the column "Posts with previous tag". **Check tags** can not be clicked while a check runs. **Stop** ends a running check (the answers so far stay in the tables and are saved to the cache).
4. **Sort tags by** (Danbooru posts or e621 posts) sorts the tables again, without a new look up.
5. **Save lists** (next to **Stop**; it can be clicked as soon as one of the tables has a row) saves both tables as two CSV files into the folder `saved_lists` of the extension (or the folder set in the settings), see below.

### Check tags

One table for the prompt and one for the negative prompt. Every tag that can appear in the prompt is one row, nothing is left out:

| Column | Meaning |
|---|---|
| Tag | the tag, written like on Danbooru (`long_hair`) |
| Danbooru posts / e621 posts | the number of posts of the tag, or of the tag that replaces it (alias) |
| Category | `general`, `artist`, `copyright`, `character` or `meta` (e621 also `species`, `invalid`, `lore`). If the two sites differ, both are named. A tag of the category `artist` or `character` makes the model draw that artist or character. |
| Aliases | the tag that replaces this tag, if the site has no tag of this name but an alias (`1girls` is replaced by `1girl`). The posts of this tag are in the columns "Danbooru posts" and "e621 posts" |
| Reverse aliases | other spellings that lead to this tag (`1girls` leads to `1girl`) |
| Implies | tags that are added automatically with this tag (for example `cat_ears` implies `animal_ears`) |
| Related tags | tags that often come with it (Danbooru: normal tags with the best match, only if the similarity is high enough; e621: the list of the site). Related tags that have very many posts themselves (like `female`) are left out. Not shown for meta tags like `highres` and for tags with very many posts (like `solo`), because their related tags are only the most common tags of the whole site. A related tag with very many posts itself (like `female` or `solo`) is left out, too . The limits are settings, see below. |
| Posts with previous tag | how many posts have this tag **and** the tag before it in the prompt together, for example `cat_ears: Danbooru 91,903; e621 0`. It shows if two tags are used together at all. `too many to count` means the site can not count a very common pair, `123+` means the site only counts up to a limit. Only asked on a site that has both tags. Can be switched off in the settings. |
| Suggestions | only for a tag with no posts on both sites: similar tags that exist, with their posts (finds typos like `large_breast`) |
| Deprecated | the site that says the tag should not be used any more: `Danbooru` (or `e621`, or both; at the moment only Danbooru has such a flag). It is a flag set by Danbooru users, not calculated here; the reason is on the wiki page of the tag (for example `eyebrows`: most characters have eyebrows, so use a more exact tag like `raised_eyebrows`). Such a tag can still have many posts and work in a model |
| Wiki | links to the wiki page of the tag on the sites that have it (the explanation of the tag) |
| Note | `not found`, `NOT KNOWN on both sites` (0 posts on both sites), `error (no answer)`, `looks like a sentence`, or the hint for a Pony only tag |

**Colors of the rows:**

| Color | Meaning |
|---|---|
| Green | posts on both sites |
| Yellow | no posts on one of the two sites |
| Red | no posts on both sites |
| none | Pony only tags and failed look ups (they say nothing about the tag) |

A tag with many posts is a tag the model knows well. A tag with few or no posts is a guess. Several tags are looked up at the same time and a row appears as soon as its tag is done (the pairs come after all tags). Every tag that exists needs a few more questions (implications, related tags, reverse aliases, the pair), so a check takes a while. The sites allow only a few requests per second (e621 about 2), so the extension keeps a pause between the requests to a site; e621 is the slow one. Saved answers of an older version are asked again once.

**What is read from the prompt:**

- Tags are cut at commas (and at `BREAK`, `AND`, `|` and brackets). Weights like `:1.2` are removed.
- Comments (`# ...`, `// ...`, `/* ... */`), extra networks (`<lora:...>`), wildcards (`__name__`) and variables (`${...}`) are ignored.
- Dynamic Prompts choices `{a|b|c}` are opened with **all** their choices (no random draw): `{red|blue} hair` gives `red_hair` and `blue_hair`, `bold{|er|ing}` gives `bold`, `bolder` and `bolding`. Groups inside groups work, too. One piece between two commas gives at most 500 variants.
- If there are not as many `{` as `}`, a warning in orange is shown above the bar. The check goes on, but the choices there are not opened, so some tags can be wrong.
- A "tag" with more than 5 words (a setting, see below) is most likely a sentence. It gets the note `looks like a sentence`. Danbooru and e621 know only short tags, so write tags separated by commas.

### Save lists

The button writes `<checkpoint>_<date>_<time>_prompt_tags.csv` and `<checkpoint>_<date>_<time>_negative_tags.csv`, for example `ponyDiffusion_2026-12-26_14-30-05_prompt_tags.csv`. `<checkpoint>` is the checkpoint selected in the WebUI, without folder, file ending and hash. The files have all columns of the table, in the sort order of **Sort tags by**, without the row colors. The column "Wiki" holds the plain addresses. The separator is a semicolon and the encoding is UTF-8, so Excel with German settings opens them directly. An empty table gives a file with only the column names; if both tables are empty, nothing is saved.

## Settings

All settings are in **Settings -> Prompt Optimizer**:

- **Danbooru URL** and **e621 URL**: the addresses of the two sites (defaults `https://danbooru.donmai.us` and `https://e621.net`). Only the address of the site is needed, the extension adds the rest by itself. An empty address or one without `http://` or `https://` uses the default. Saved answers are kept per site name, not per address: after you change an address, use **Reset Tag Cache** if the new site gives other numbers.
- **Folder for "Save lists"**: default is `saved_lists`, which is the folder `saved_lists` of the extension. A full path (like `D:\lists`) is used as it is, a relative path (also with `\` or `/` at the start) starts at the extension folder, an empty field means the default. `~` at the start means your user folder (`~\lists`), and Windows variables like `%USERPROFILE%` are replaced (a variable that does not exist stays as it is). The folder is made if it does not exist. Git ignores `saved_lists` and all `*.csv` files of the extension.
- **Tag cache expires after (days, 0 = never)**: default 30. With 0 an answer never gets too old.
- **Ask e621 for implications and reverse aliases**: default on. e621 is the slow site (2 requests per second), and these two questions are 2 of its 3 requests per tag. Switch off to check faster; the two columns then only have the Danbooru values. A tag saved without them gets them when its cache entry is asked again (or after **Reset Tag Cache**).
- **Look up "Posts with previous tag"**: default on. Switch off to save 1 or 2 requests per tag (Danbooru is slow at counting pairs). The column stays empty.
- **Limits of the table** (they only cut the lists when they are shown, so a change works at the next **Check tags** without new questions):
    - **Longest tag (words)**: default 5 (up to 10). A longer text gets the note `looks like a sentence`.
    - **Related tags shown per site**: default 10 (up to 10).
    - **Suggestions shown per site**: default 10 (up to 10).
    - **Reverse aliases shown per site**: default 10 (up to 10).
    - **Related tags: lowest similarity** (Danbooru only, 0 to 1): default 0.12. A related tag below this is only a weak connection (it often appears with the tag but means something else). e621 gives no similarity.
    - **Skip related tags if the checked tag has this many posts or more**: default 100000 (0 = no limit). Such a tag is not even asked for related tags, to save a request. If you raise this value later, tags that were skipped get their related tags when their cache entry is asked again (or after **Reset Tag Cache**).
    - **Hide related tags that have this many posts or more**: default 1000000 (0 = no limit). A related tag with this many posts or more is left out. e621 gives mostly very common tags (like `female`, `mammal` or `solo`), which say nothing. The posts of the e621 related tags are asked in one extra request per tag (Danbooru gives them already). If you set a limit later after it was 0, use **Reset Tag Cache**.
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
