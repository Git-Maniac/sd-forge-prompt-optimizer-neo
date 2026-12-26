# Writes the two tag tables (prompt and negative prompt) as CSV files into the folder "saved_lists"
# (or into the folder written in the settings).
# Used by the button "Save lists" of the Prompt Optimizer tab.

import csv
import os
import re
from datetime import datetime

from prompt_optimizer_lib import tag_lookup

EXTENSION_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The value of the setting at the start. It is a relative path, so it starts at the extension folder.
DEFAULT_SAVE_SETTING = "saved_lists"

# The folder that is used if the setting is empty
DEFAULT_SAVE_FOLDER = os.path.join(EXTENSION_FOLDER, DEFAULT_SAVE_SETTING)

# A semicolon, so Excel with German (or Swiss) settings shows the columns at a double click
CSV_DELIMITER = ";"

# "utf-8-sig" puts a mark at the start of the file, without it Excel shows letters like "é" wrongly
CSV_ENCODING = "utf-8-sig"


# Puts the value of a Windows variable in the place of "%NAME%", for example "%USERPROFILE%".
# A variable that does not exist stays as it is, like Windows does it.
# (os.path.expandvars is not used: it would also replace "$NAME", which can be a real part of a folder name.)
def expand_windows_variables(text):
    def value_of(match):
        return os.environ.get(match.group(1), match.group(0))

    return re.sub(r"%([^%\\/]+)%", value_of, text)


# "~" at the start means the folder of the user, but only alone or before a slash: "~old" is a normal folder name
def expand_user_folder(text):
    if text == "~" or text.startswith(("~/", "~\\")):
        return os.path.expanduser(text)
    return text


# Gives the folder for the CSV files from the text of the setting.
# An empty text gives the default folder. A relative path starts at the extension folder, a full path is used as it is.
def get_save_folder(setting_text):
    text = str(setting_text or "").strip()
    if text == "":
        return DEFAULT_SAVE_FOLDER

    # first the variables and "~", because they decide if it is a full path
    text = expand_user_folder(expand_windows_variables(text))

    # a path with a drive letter or a full path: nothing to add
    if os.path.isabs(text) or os.path.splitdrive(text)[0] != "":
        return os.path.normpath(text)

    # a path like "\my_lists" is relative too, so the slash at the start is removed
    return os.path.normpath(os.path.join(EXTENSION_FOLDER, text.lstrip("\\/")))


# Gives the name of a checkpoint without folders, file ending and hash:
# "Pony\ponyDiffusion.safetensors [67ab2fd8ec]" -> "ponyDiffusion"
def clean_checkpoint_name(checkpoint_title):
    title = str(checkpoint_title or "")

    # the hash in square brackets at the end
    title = re.sub(r"\s*\[[0-9a-fA-F]+\]$", "", title)

    # the folders: the title can have "\" (Windows) or "/"
    file_name = title.replace("\\", "/").split("/")[-1]
    name = os.path.splitext(file_name)[0]

    if name == "":
        return "no_checkpoint"
    return name


# The column "Wiki" holds Markdown links "[Danbooru](address)": in the file only the addresses are wanted
def links_to_addresses(text):
    addresses = re.findall(r"\]\(([^)]*)\)", str(text))
    return " ".join(addresses)


# An empty table gives one row with empty cells: such rows are not written
def remove_empty_rows(rows):
    return [row for row in rows if len(row) > 0 and row[0]]


# Writes one table (with the column names as first line)
def write_csv(path, rows):
    wiki_column = tag_lookup.ROW_HEADERS.index("Wiki")

    # newline="" is what the csv module needs, otherwise Windows gets empty lines between the rows
    with open(path, "w", encoding=CSV_ENCODING, newline="") as file:
        writer = csv.writer(file, delimiter=CSV_DELIMITER)
        writer.writerow(tag_lookup.ROW_HEADERS)

        for row in rows:
            row = list(row)
            row[wiki_column] = links_to_addresses(row[wiki_column])
            writer.writerow(row)


# Saves both tables and gives a message for the page
def save_lists(prompt_rows, negative_rows, checkpoint_title, folder):
    prompt_rows = remove_empty_rows(prompt_rows)
    negative_rows = remove_empty_rows(negative_rows)

    if not prompt_rows and not negative_rows:
        return "Nothing to save: both tables are empty. Click \"Check tags\" first."

    # the start of both file names, for example "ponyDiffusion_2026-12-26_14-30-05" (":" is not allowed in file names)
    time_text = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    start = f"{clean_checkpoint_name(checkpoint_title)}_{time_text}"
    prompt_file = f"{start}_prompt_tags.csv"
    negative_file = f"{start}_negative_tags.csv"

    try:
        os.makedirs(folder, exist_ok=True)
        write_csv(os.path.join(folder, prompt_file), prompt_rows)
        write_csv(os.path.join(folder, negative_file), negative_rows)
    except (OSError, ValueError) as error:
        return f"Could not save the lists in {folder}: {error}. Check the folder in Settings -> Prompt Optimizer."

    return f"Saved in {folder}: {prompt_file} and {negative_file}"
