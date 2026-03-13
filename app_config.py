import argparse
import json
import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass
class AppConfig:
    download_dir: str
    remote_host: str | None
    remote_user: str | None
    base_remote_dir: str | None
    discord_webhook_url: str | None
    mloader_bin: str


def parse_args():
    parser = argparse.ArgumentParser(description="Jumpstart MangaPlus chapter downloads")
    parser.add_argument("--config", type=str, default="config.env", help="Path to the config env file")
    parser.add_argument(
        "--manga-list",
        type=str,
        default="manga_list.json",
        help="Path to the manga list JSON file",
    )
    parser.add_argument(
        "--batch",
        action="store_true",
        help="Process every manga in the list instead of launching the TUI",
    )
    parser.add_argument(
        "--title",
        type=str,
        help="Process a single manga title directly without launching the TUI",
    )
    return parser.parse_args()


def load_config(config_path):
    load_dotenv(dotenv_path=config_path)
    configured_mloader = os.getenv("MLOADER_BIN")
    default_mloader = ".venv/bin/mloader" if os.path.exists(".venv/bin/mloader") else "mloader"
    return AppConfig(
        download_dir=os.getenv("DOWNLOAD_DIR", "manga_downloads"),
        remote_host=os.getenv("REMOTE_HOST"),
        remote_user=os.getenv("REMOTE_USER"),
        base_remote_dir=os.getenv("BASE_REMOTE_DIR"),
        discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL"),
        mloader_bin=configured_mloader or default_mloader,
    )


def load_manga_list(manga_list_path):
    try:
        with open(manga_list_path, "r", encoding="utf-8") as handle:
            manga_list = json.load(handle)
    except FileNotFoundError as exc:
        raise SystemExit(f"Manga list file not found: {manga_list_path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in manga list file: {manga_list_path}") from exc

    if not isinstance(manga_list, list):
        raise SystemExit(f"Invalid manga list format in {manga_list_path}: expected a JSON array")

    return manga_list
