from dataclasses import dataclass


@dataclass
class BatchSummary:
    successful: int = 0
    skipped: int = 0
    failed: int = 0

    @property
    def total(self):
        return self.successful + self.skipped + self.failed


def process_batch(manga_list, downloader, logger, progress_callback=None, notify_summary=True):
    logger.info("Starting manga download process for %s manga series", len(manga_list))
    summary = BatchSummary()

    for index, manga in enumerate(manga_list, start=1):
        manga_name = manga.get("name")
        manga_id = manga.get("id")

        if progress_callback:
            progress_callback("starting", index, len(manga_list), manga_name or "<invalid>", None)

        if not manga_name or not manga_id:
            logger.error("Invalid manga entry: %s", manga)
            summary.failed += 1
            if progress_callback:
                progress_callback("finished", index, len(manga_list), manga_name or "<invalid>", False)
            continue

        result = downloader.download_manga(manga_name, manga_id)
        if result == "skipped":
            summary.skipped += 1
        elif result:
            summary.successful += 1
        else:
            summary.failed += 1

        if progress_callback:
            progress_callback("finished", index, len(manga_list), manga_name, result)

        logger.info("-" * 50)

    logger.info(
        "Download process complete. Successful: %s, Skipped: %s, Failed: %s",
        summary.successful,
        summary.skipped,
        summary.failed,
    )
    if notify_summary:
        downloader.send_discord_message(
            f"Manga download batch complete! {summary.successful} transferred, "
            f"{summary.skipped} skipped, {summary.failed} failed"
        )
    return summary


def process_single(title, manga_list, downloader):
    matching = next((manga for manga in manga_list if manga.get("name", "").casefold() == title.casefold()), None)
    if not matching:
        raise SystemExit(f"Manga title not found: {title}")

    result = downloader.download_manga(matching["name"], matching["id"])
    if not result:
        raise SystemExit(1)
