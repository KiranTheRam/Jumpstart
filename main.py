import curses
import logging

from app_config import load_config, load_manga_list, parse_args
from catalog import MangaPlusCatalog
from diagnostics import DiagnosticsRunner
from downloader import MangaDownloader
import library_store
from logging_utils import UILogHandler, setup_logging
from tui import MangaTUI
from workflows import process_batch, process_single


def main():
    args = parse_args()
    logger = setup_logging(stream=bool(args.batch or args.title))
    config = load_config(args.config)
    manga_list = load_manga_list(args.manga_list)
    downloader = MangaDownloader(config, logger)

    if args.title:
        process_single(args.title, manga_list, downloader)
        return

    if args.batch:
        process_batch(manga_list, downloader, logger)
        return

    catalog = MangaPlusCatalog(logger)
    diagnostics = DiagnosticsRunner(config, logger)
    tui = MangaTUI(manga_list, args.manga_list, downloader, logger, catalog, library_store, diagnostics)
    ui_handler = UILogHandler(tui)
    ui_handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
    logger.addHandler(ui_handler)

    try:
        curses.wrapper(tui.loop)
    except curses.error as exc:
        raise SystemExit(f"Failed to launch TUI: {exc}") from exc


if __name__ == "__main__":
    main()
