# SD Forge Prompt Optimizer Neo

An extension for [sd-webui-forge-neo](https://github.com/Haoming02/sd-webui-forge-classic). It works alone, no other extension is needed.

It adds a **Prompt Optimizer** tab to the Extra Networks area of the txt2img and img2img pages (next to Lora, Checkpoints and so on). It reads the prompt and the negative prompt from the boxes of the page when you click a button, and helps to tune prompts for Pony XL and Illustrious XL:

- **Count tokens**: shows the CLIP tokens of every `BREAK` block (min / average / max over many draws) and marks blocks over 75 tokens, because the WebUI cuts those in the middle of the text. Dynamic Prompts choices like `{a|b|c}` are drawn many times, so the longest case is found.
- **Check tags**: looks up every tag of the prompt on Danbooru and e621 and shows the number of posts, aliases and tags that are not known. Only tag names are sent. Pony only tags (`score_*`, `source_*`, `rating_*`) are not on these sites and are marked. The tables are sorted from the most posts to the fewest; the choice **Sort tags by** (Danbooru posts or e621 posts) sorts them again without a new look up.

## Tag cache

Every answer of Danbooru and e621 is saved in `cache/tag_cache.json`, so a tag is asked only once. Each saved answer has its own time and is asked again when it is older than the days set in **Settings -> Prompt Optimizer**:

- **Tag cache expires after (days, 0 = never)**: default 30. With 0 an answer never gets too old.
- **Danbooru URL** and **e621 URL**: the addresses of the two sites (defaults `https://danbooru.donmai.us` and `https://e621.net`). An empty address or one without `http://` or `https://` uses the default. Saved answers are kept per site name, not per address: after you change an address, use **Reset Tag Cache** if the new site gives other numbers.
- **Reset Tag Cache**: deletes the cache file. All tags are asked again at the next **Check tags**.

An answer with 0 posts (on Danbooru or on e621) is shown in the table but not kept in the cache, so that site is asked again every time (a tag that appears there later is found at once). The answer of the other site stays in the cache if it has posts. Failed questions (no internet, site down) are asked again, too.

## Install

Go to the `extensions` folder of the WebUI and run:

```
git clone https://github.com/Git-Maniac/sd-forge-prompt-optimizer-neo.git
```

Then restart the WebUI.
