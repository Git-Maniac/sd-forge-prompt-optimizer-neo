# Changelog

## [Unreleased]

### Added
- Tab "Prompt Optimizer" in the Extra Networks area of txt2img and img2img (it reads the prompt and the negative prompt of the page) with the buttons "Count tokens" and "Check tags" (see README).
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
