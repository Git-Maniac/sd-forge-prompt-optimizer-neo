# Changelog

## [Unreleased]

### Added
- Tab "Prompt Optimizer" in the Extra Networks area of txt2img and img2img (it reads the prompt and the negative prompt of the page) with the button "Check tags" (see README).
- Tag tables are sorted from the most posts to the fewest. The choice "Sort tags by" (Danbooru posts or e621 posts) sorts the tables again without a new look up. While the tags are looked up, the tables are sorted at every step.
- Saved tag answers (`cache/tag_cache.json`) expire: after 30 days (default) a tag is asked again on Danbooru and e621. Setting "Tag cache expires after (days, 0 = never)" in Settings -> Prompt Optimizer. Answers saved without a time are asked again once.
- An answer with 0 posts (on Danbooru or on e621) is shown in the table but not kept in the cache, for each site on its own (it is asked again every time, so a tag that appears on a site later is found). The answer of the other site stays in the cache if it has posts. Such entries from an older cache file are removed when the file is read.
- Button "Reset Tag Cache" in Settings -> Prompt Optimizer: deletes the cache file `cache/tag_cache.json`.
- Setting "Tag cache expires after (days, 0 = never)" is a slider from 0 to 365 with a number box, like other number settings of the WebUI.
- Button "Reset Tag Cache": narrow width (`style.css`).
- Button "Reset Tag Cache": some space above it (`style.css`).
- README: describes the sorting and the tag cache (expiry and reset).
- Settings "Danbooru URL" and "e621 URL": the two addresses can be changed (defaults `https://danbooru.donmai.us` and `https://e621.net`). An empty address or one without `http://` or `https://` uses the default.
- README: new sections "How to use" and "Settings", the columns of both tables are explained.
- "Check tags" shows a bar while the tags are looked up (orange, "Checked x of y tags") and fills the tables step by step. "Stop" ends the check and keeps the rows found so far.
- The rows of the tag tables are colored: green (posts on both sites), yellow (no posts on one site), red (no posts on both sites). Pony only tags and failed look ups get no color.
- New table columns: "Category", "Deprecated" (Danbooru only), "Implies", "Related tags" and "Suggestions" (similar tags for a tag with no posts on both sites).
- New table columns: "Reverse aliases" (other spellings that lead to the tag), "Posts with previous tag" (how many posts have the tag and the tag before it together; the answers of the pairs are cached) and "Wiki" (links to the wiki pages).
- Note "looks like a sentence" for a tag with more than 5 words.
- Warning above the bar when the prompt has not as many `{` as `}`.

### Changed
- All choices of `{a|b|c}` are opened, no random draws any more: `{red|blue} hair` gives `red_hair` and `blue_hair`, `bold{|er|ing}` gives `bold`, `bolder` and `bolding`. Every piece between two commas is opened for itself (at most 500 variants). The slider "Number of draws" is removed.
- Saved answers get a version number. Answers of an older version are asked again once, because they have not the new fields.
- The note of a Pony only tag is shorter ("Pony XL tag, not on the sites").
- README: describes the new columns, the colors and how the prompt is read.

### Removed
- Buttons "Count tokens", "Suggest blocks" and "Build blocks" (they were only in the development versions) with their code, the file `block_categories.txt` and the slider "Number of draws".
