# Jumpstart

Jumpstart downloads the latest chapter for selected MangaPlus titles, renames the resulting `.cbz`, and transfers it to a remote server.

It supports:

- an interactive TUI for browsing, downloading, searching MangaPlus titles, and adding or removing entries
- a batch mode to process every configured title
- a single-title mode to run one title directly from the command line

## Setup

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your local runtime files from the examples:

```bash
cp config.env.example config.env
cp manga_list.example.json manga_list.json
```

Then edit `config.env` with your local paths and credentials, and populate `manga_list.json` with the MangaPlus titles you want to track.

`config.env` and `manga_list.json` are intentionally ignored by git so your live configuration and library do not get committed.

## TUI Usage

Launch the TUI:

```bash
python3 main.py
```

Controls:

- `Up` / `Down`: move through the list
- `Enter`: download the selected manga
- `a`: download all configured manga
- `s`: search MangaPlus for downloadable titles and add them to the list
- `x`: remove the selected configured title
- `d`: run startup diagnostics again
- `b`: return from search results to the main list
- `q`: quit

When downloading a title, the app:

1. downloads the latest chapter from MangaPlus with `mloader`
2. renames the `.cbz` to `{MANGA_NAME} ch. {chapter}.cbz`
3. checks whether the file already exists on the remote server
4. transfers it with `rsync` if needed
5. deletes the local `.cbz` after a successful transfer or skip

## Script Usage

Run all configured titles without the TUI:

```bash
python3 main.py --batch
```

Run one configured title directly:

```bash
python3 main.py --title "Dandadan"
```

You can also point to different config or title files:

```bash
python3 main.py --config config.env --manga-list manga_list.json
```
