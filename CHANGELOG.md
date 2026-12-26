# Changelog

## [Unreleased]

### Added
- Button "Save tags" next to "Stop" (active when no check runs and a table has a row): saves both tag tables as two CSV files (semicolon) into the folder `saved_tags`, named after the checkpoint, date and time.
- Setting "Folder for 'Save tags'" (full path, or relative to the extension folder; `~` and `%NAME%` variables work).
- Tab "Prompt Analyzer" in the Extra Networks area of txt2img and img2img (it reads the prompt and the negative prompt of the page) with the button "Check tags" (see README).
- Tag tables are sorted from the most posts to the fewest. The choice "Sort tags by" (Danbooru posts or e621 posts) sorts the tables again without a new look up. While the tags are looked up, the tables are sorted at every step.
- Saved tag answers (`cache/tag_cache.json`) expire: after 30 days (default) a tag is asked again on Danbooru and e621. Setting "Tag cache expires after (days, 0 = never)" in Settings -> Prompt Analyzer. Answers saved without a time are asked again once.
- An answer with 0 posts (on Danbooru or on e621) is shown in the table but not kept in the cache, for each site on its own (it is asked again every time, so a tag that appears on a site later is found). The answer of the other site stays in the cache if it has posts. Such entries from an older cache file are removed when the file is read.
- Button "Reset Tag Cache" in Settings -> Prompt Analyzer: deletes the cache file `cache/tag_cache.json`.
- Setting "Tag cache expires after (days, 0 = never)" is a slider from 0 to 365 with a number box, like other number settings of the WebUI.
- Button "Reset Tag Cache": narrow width (`style.css`).
- Button "Reset Tag Cache": some space above it (`style.css`).
- README: describes the sorting and the tag cache (expiry and reset).
- Settings "Danbooru URL" and "e621 URL": the two addresses can be changed (defaults `https://danbooru.donmai.us` and `https://e621.net`). An empty address or one without `http://` or `https://` uses the default.
- README: new sections "How to use" and "Settings", the columns of both tables are explained.
- "Check tags" shows a bar while the tags are looked up (orange, "Checked x of y tags") and fills the tables step by step. "Stop" (only active while a check runs) ends the check and keeps the rows found so far.
- The rows of the tag tables are colored: green (posts on both sites), yellow (no posts on one site), red (no posts on both sites). Pony only tags and failed look ups get no color.
- New table columns: "Category", "Deprecated" (Danbooru only), "Implies", "Related tags" and "Suggestions" (similar tags for a tag with no posts on both sites).
- New table columns: "Reverse aliases" (other spellings that lead to the tag), "Posts with previous tag" (how many posts have the tag and the tag before it together; the answers of the pairs are cached) and "Wiki" (links to the wiki pages).
- Note "looks like a sentence" for a tag with more than 5 words.
- Warning above the bar when the prompt has not as many `{` as `}`.

- Settings for the limits of the table: "Longest tag (words)", "Related tags shown per site", "Related tags: lowest similarity" (Danbooru only), "Skip related tags if the checked tag has this many posts or more", "Suggestions shown per site" and "Reverse aliases shown per site". The lists are saved in full in the cache and cut when they are shown, so a changed limit works at once.
- Setting "Look up Posts with previous tag": switch off to skip the pair questions (the column stays empty).
- Setting "Ask e621 for implications and reverse aliases": switch off to check faster (e621 allows only about 2 requests per second).
- No related tags for meta tags (like `highres`) and, by default, for tags with 100000 posts or more (their related tags are only the most common tags of the site). For Danbooru a related tag needs a similarity of at least 0.12.
- "Check tags" can not be clicked while a check runs, and the bar names the tag that was checked last.

### Changed
- Several tags (4) are looked up at the same time, and Danbooru and e621 are asked at the same time. A pause between the requests to one site keeps the rate limits (Danbooru 0.15 s, e621 0.6 s). Only the page writes to the cache, the worker threads only read it. The tables fill as tags are done; the pairs ("Posts with previous tag") come in a second step.
- All choices of `{a|b|c}` are opened, no random draws any more: `{red|blue} hair` gives `red_hair` and `blue_hair`, `bold{|er|ing}` gives `bold`, `bolder` and `bolding`. Every piece between two commas is opened for itself (at most 500 variants). The slider "Number of draws" is removed.
- Saved answers get a version number. Answers of an older version are asked again once, because they have not the new fields.
- The note of a Pony only tag is shorter ("Pony XL tag, not on the sites").
- README: describes the new columns, the colors and how the prompt is read.
- The three list limits ("Related tags", "Suggestions" and "Reverse aliases" shown per site) start at their highest value (10). The slider "Longest tag (words)" goes up to 10 (was 20).
- Related tags with very many posts themselves (like `female`, `solo` or `mammal` on e621) are left out. New setting "Hide related tags that have this many posts or more" (default 1000000, 0 = no limit; a test on both sites showed that this leaves out the general tags and keeps the useful ones) (the posts of the e621 related tags come from one more request per tag). Saved answers are asked again once.
- New order of the table columns: Tag, Danbooru posts, e621 posts, Category, Aliases, Reverse aliases, Implies, Related tags, Posts with previous tag, Suggestions, Deprecated, Wiki, Note.
- Column "Deprecated" names the site that says so (`Danbooru`, `e621` or both) instead of `yes`.
- New table column "Aliases" with the tag that replaces the tag on a site. The note "alias of ..." is gone, the Note column keeps `not found`, errors and the other notes.
- Pony only tags are always the last rows of the tag tables, so unknown tags (0 posts, red) come right after the tags with posts.
- The tag tables: a column is only as wide as its content (`style.css`), an almost empty column like "Suggestions" is not wide any more.

### Fixed
- "Sort tags by" gave an `IndexError` when a table was empty.
- Column "Related tags" showed `e621: []` for a tag without related tags (e621 gives the text `[]` for it, which was read as a tag name).

### Removed
- Buttons "Count tokens", "Suggest blocks" and "Build blocks" (they were only in the development versions) with their code, the file `block_categories.txt` and the slider "Number of draws".
