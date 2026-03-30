# Jumpstart

Jumpstart downloads the latest chapter for selected MangaPlus titles, renames the resulting `.cbz`, and transfers it to a remote server.

It supports:

- an interactive TUI for browsing, downloading, searching MangaPlus titles, and adding or removing entries
- a batch mode to process every configured title
- a single-title mode to run one title directly from the command line

## Setup

Create the local virtual environment and install dependencies:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pip install --force-reinstall mloader
```

Create your local runtime files from the examples:

```bash
cp config.env.example config.env
cp manga_list.example.json manga_list.json
```

Then edit `config.env` with your local paths and credentials, and populate `manga_list.json` with the MangaPlus titles you want to track.

`config.env` and `manga_list.json` are intentionally ignored by git so your live configuration and library do not get committed.

For remote transfers, set `REMOTE_HOST` for your normal network path. If you also want an off-network path through Tailscale, set `TAILSCALE_HOST` to the server's Tailscale IP or MagicDNS name. On startup, Jumpstart tests the normal host first and automatically falls back to the Tailscale host if the normal SSH connection fails.

To install a `jumpstart` command that works from any directory, run:

```bash
./install.sh
```

The installer creates `.venv` if needed, installs the Python dependencies, reinstalls `mloader` inside that local virtual environment, and symlinks the repo's [jumpstart](/home/kiran/ai/code/Jumpstart/jumpstart) launcher into a user bin directory.

If you want to choose the install location explicitly, pass a bin directory:

```bash
./install.sh ~/.local/bin
```

If the installer tells you the chosen directory is not on your `PATH`, add the printed `export PATH=...` line to your shell config and restart the shell.

## TUI Usage

Launch the TUI:

```bash
jumpstart
```

You can still launch it directly from the repo after activating the virtual environment:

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
