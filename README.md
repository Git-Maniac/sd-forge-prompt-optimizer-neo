# SD Forge Prompt Optimizer Neo

An extension for [sd-webui-forge-neo](https://github.com/Haoming02/sd-webui-forge-classic). It works alone, no other extension is needed.

It adds a **Prompt Optimizer** tab to the Extra Networks area of the txt2img and img2img pages (next to Lora, Checkpoints and so on). It reads the prompt and the negative prompt from the boxes of the page when you click a button, and helps to tune prompts for Pony XL and Illustrious XL:

- **Count tokens**: shows the CLIP tokens of every `BREAK` block (min / average / max over many draws) and marks blocks over 75 tokens, because the WebUI cuts those in the middle of the text. Dynamic Prompts choices like `{a|b|c}` are drawn many times, so the longest case is found.
- **Check tags**: looks up every tag of the prompt on Danbooru and e621 and shows the number of posts, aliases and tags that are not known. Only tag names are sent. Answers are saved in `cache/tag_cache.json`. Pony only tags (`score_*`, `source_*`, `rating_*`) are not on these sites and are marked.

## Install

Go to the `extensions` folder of the WebUI and run:

```
git clone https://github.com/Git-Maniac/sd-forge-prompt-optimizer-neo.git
```

Then restart the WebUI.
