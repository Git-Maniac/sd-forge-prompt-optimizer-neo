# Counts the CLIP tokens of every BREAK block of a prompt.
#
# The text encoder of Stable Diffusion (and Pony XL / Illustrious XL) reads 75 tokens at a time.
# A block with more than 75 tokens is cut by the WebUI in the middle of the text, which often
# splits a tag. So the goal is: every BREAK block has 75 tokens or less.
#
# The tokenizer is the one that comes with Forge (folder backend/huggingface), no other extension is needed.

import math
import os

from prompt_optimizer_lib import prompt_draw

# The size of one block. This is the only place where the number is written.
TOKEN_LIMIT = 75

# The tokenizer is loaded only once, at the first count (loading takes a moment)
tokenizer = None

# Blocks that were counted already (many blocks have no {choices} and are the same in every draw)
count_cache = {}


# Gives the CLIP tokenizer. Loads it at the first call.
def get_tokenizer():
    global tokenizer
    if tokenizer is not None:
        return tokenizer

    # imported here and not at the top, so the start of the WebUI stays fast
    from transformers import CLIPTokenizer

    from modules import paths

    # SDXL (and so Pony XL and Illustrious XL) uses the same tokenizer as Stable Diffusion 1.5
    folder = os.path.join(paths.script_path, "backend", "huggingface", "runwayml", "stable-diffusion-v1-5", "tokenizer")
    tokenizer = CLIPTokenizer.from_pretrained(folder)
    return tokenizer


# Counts the tokens of one block of text.
def count_tokens(block_text):
    if block_text in count_cache:
        return count_cache[block_text]

    # imported here for the same reason as above
    from backend.text_processing import parsing

    # take away the brackets and weights: "(smile:1.2)" counts as "smile", like in the WebUI
    parts = parsing.parse_prompt_attention(block_text, "Original")
    plain_text = ""
    for part, weight in parts:
        plain_text += part

    plain_text = plain_text.strip()
    if plain_text == "":
        count_cache[block_text] = 0
        return 0

    result = get_tokenizer()(plain_text, truncation=False, add_special_tokens=False)
    count = len(result["input_ids"])

    count_cache[block_text] = count
    return count


# Gives the text for the "Block" column: the first words of the block.
def make_preview(block_text):
    one_line = " ".join(block_text.split())
    if len(one_line) <= 50:
        return one_line
    return one_line[:50] + "..."


# Gives the text for the "Status" column.
def make_status(biggest):
    if biggest <= TOKEN_LIMIT:
        return "OK"

    chunks = math.ceil(biggest / TOKEN_LIMIT)
    return f"TOO LONG (up to {biggest} tokens, the WebUI cuts it into {chunks} blocks)"


# Measures every BREAK block over all draws.
# Gives rows for the table: [block number, start of the block, smallest, average, biggest, status]
def measure_blocks(draws):
    counts = {}      # block number -> list of token counts (one per draw)
    previews = {}    # block number -> the text of the block in the first draw that has it

    for drawn_text in draws:
        blocks = prompt_draw.split_blocks(drawn_text)

        for number, block in enumerate(blocks):
            if number not in counts:
                counts[number] = []
                previews[number] = make_preview(block)
            counts[number].append(count_tokens(block))

    rows = []
    for number in sorted(counts):
        block_counts = counts[number]
        smallest = min(block_counts)
        biggest = max(block_counts)
        average = round(sum(block_counts) / len(block_counts), 1)
        rows.append([number + 1, previews[number], smallest, average, biggest, make_status(biggest)])

    return rows
