import curses

from workflows import process_batch


class MangaTUI:
    def __init__(self, manga_list, manga_list_path, downloader, logger, catalog, library_store, diagnostics):
        self.manga_list = manga_list
        self.manga_list_path = manga_list_path
        self.downloader = downloader
        self.logger = logger
        self.catalog = catalog
        self.library_store = library_store
        self.diagnostics = diagnostics
        self.mode = "library"
        self.selected_index = 0
        self.library_selected_index = 0
        self.search_selected_index = 0
        self.search_results = []
        self.search_query = ""
        self.log_lines = []
        self.status = "Enter: download  a: download all  s: search  x: remove  d: diagnostics  q: quit"
        self.screen = None

    def append_log(self, message):
        self.log_lines.append(message)
        self.log_lines = self.log_lines[-500:]
        if self.screen is not None:
            self.render()

    def draw_box(self, y, x, height, width, title):
        if height < 3 or width < 4:
            return
        self.screen.addstr(y, x, "+" + "-" * (width - 2) + "+")
        for row in range(1, height - 1):
            self.screen.addstr(y + row, x, "|")
            self.screen.addstr(y + row, x + width - 1, "|")
        self.screen.addstr(y + height - 1, x, "+" + "-" * (width - 2) + "+")
        label = f" {title} "
        if len(label) < width - 2:
            self.screen.addstr(y, x + 2, label[: width - 4])

    def active_items(self):
        if self.mode == "search":
            return self.search_results
        return self.manga_list

    def clamp_selection(self):
        self.selected_index = min(self.selected_index, max(0, len(self.active_items()) - 1))

    def list_title(self):
        if self.mode == "search":
            return f"Search Results: {self.search_query}"
        return "Available Manga"

    def help_text(self):
        if self.mode == "search":
            return "Up/Down: move  Enter: add selected title  b: back  s: search again  q: quit"
        return (
            "Up/Down: move  Enter: download  a: all  s: search  "
            "x: remove  d: diagnostics  q: quit"
        )

    def set_mode(self, mode):
        if mode == "search":
            self.library_selected_index = self.selected_index
            self.selected_index = min(self.search_selected_index, max(0, len(self.search_results) - 1))
        else:
            self.search_selected_index = self.selected_index
            self.selected_index = min(self.library_selected_index, max(0, len(self.manga_list) - 1))
        self.mode = mode
        self.clamp_selection()

    def prompt(self, prompt_text):
        height, width = self.screen.getmaxyx()
        self.screen.move(height - 1, 0)
        self.screen.clrtoeol()
        self.screen.addnstr(height - 1, 0, prompt_text, width - 1)
        curses.echo()
        curses.curs_set(1)
        try:
            raw_value = self.screen.getstr(height - 1, min(len(prompt_text), width - 1), max(1, width - len(prompt_text) - 1))
        finally:
            curses.noecho()
            curses.curs_set(0)
        self.render()
        return raw_value.decode("utf-8").strip()

    def render(self):
        self.screen.erase()
        height, width = self.screen.getmaxyx()
        minimum_height = 12
        minimum_width = 50
        if height < minimum_height or width < minimum_width:
            warning = f"Resize terminal to at least {minimum_width}x{minimum_height}."
            self.screen.addnstr(0, 0, warning, width - 1)
            self.screen.refresh()
            return

        header = "Jumpstart"
        help_text = self.help_text()
        self.screen.addnstr(0, 2, header, width - 4, curses.A_BOLD)
        self.screen.addnstr(1, 2, help_text, width - 4)
        self.screen.addnstr(2, 2, self.status, width - 4)

        available_height = height - 4
        items = self.active_items()
        list_height = min(max(4, len(items) + 2), max(4, available_height // 2))
        log_height = available_height - list_height
        if log_height < 4:
            list_height = max(4, list_height - (4 - log_height))
            log_height = available_height - list_height
        log_y = 4 + list_height

        self.draw_box(4, 1, list_height, width - 2, self.list_title())
        visible_rows = max(1, list_height - 2)
        start_index = 0
        if self.selected_index >= visible_rows:
            start_index = self.selected_index - visible_rows + 1

        for row in range(visible_rows):
            item_index = start_index + row
            if item_index >= len(items):
                break
            item = items[item_index]
            if self.mode == "search":
                name = f"{item.name} [{item.author}]"
            else:
                name = item.get("name", "<missing name>")
            line = f" {name}"
            attr = curses.A_REVERSE if item_index == self.selected_index else curses.A_NORMAL
            self.screen.addnstr(5 + row, 3, line, width - 6, attr)

        self.draw_box(log_y, 1, log_height, width - 2, "Activity")
        visible_logs = max(1, log_height - 2)
        for offset, line in enumerate(self.log_lines[-visible_logs:]):
            self.screen.addnstr(log_y + 1 + offset, 3, line, width - 6)

        self.screen.refresh()

    def search_titles(self):
        query = self.prompt("Search MangaPlus: ")
        if not query:
            self.status = "Search cancelled."
            self.render()
            return

        existing_ids = {str(entry.get("id")) for entry in self.manga_list}
        self.status = f"Searching MangaPlus for '{query}'..."
        self.render()
        try:
            results = self.catalog.search_downloadable_titles(query, existing_ids=existing_ids)
        except Exception as exc:
            self.status = f"Search failed: {exc}"
            self.logger.error("Search failed for %s: %s", query, exc)
            self.render()
            return

        if not results:
            self.search_results = []
            self.search_query = query
            self.status = f"No addable titles with downloadable latest chapters found for '{query}'."
            self.set_mode("library")
            self.render()
            return

        self.search_results = results
        self.search_query = query
        self.search_selected_index = 0
        self.set_mode("search")
        self.status = f"Found {len(results)} addable titles for '{query}'. Press Enter to add one."
        self.render()

    def run_diagnostics(self):
        self.status = "Running startup diagnostics..."
        self.render()
        summary = self.diagnostics.run()
        if summary.failed:
            self.status = f"Diagnostics: {summary.passed} passed, {summary.failed} failed. Check activity log."
        else:
            self.status = f"Diagnostics: all {summary.passed} checks passed."
        self.render()

    def confirm(self, prompt_text):
        response = self.prompt(f"{prompt_text} [y/N]: ")
        return response.casefold() in {"y", "yes"}

    def add_selected_search_result(self):
        if not self.search_results:
            self.status = "No search results to add."
            self.render()
            return

        title = self.search_results[self.selected_index]
        added = self.library_store.add_manga_entry(self.manga_list_path, self.manga_list, title)
        if not added:
            self.status = f"{title.name} is already in your list."
            self.set_mode("library")
            self.render()
            return

        self.library_selected_index = next(
            (index for index, entry in enumerate(self.manga_list) if str(entry.get("id")) == str(title.title_id)),
            0,
        )
        self.status = f"Added {title.name} to manga_list.json."
        self.set_mode("library")
        self.render()

    def remove_selected(self):
        if self.mode != "library" or not self.manga_list:
            self.status = "No configured manga selected to remove."
            self.render()
            return

        entry = self.manga_list[self.selected_index]
        name = entry.get("name", "<unknown>")
        if not self.confirm(f"Remove {name}?"):
            self.status = f"Remove cancelled for {name}."
            self.render()
            return

        try:
            self.library_store.remove_manga_entry(self.manga_list_path, self.manga_list, self.selected_index)
        except IndexError as exc:
            self.status = f"Remove failed: {exc}"
            self.render()
            return

        self.library_selected_index = min(self.selected_index, max(0, len(self.manga_list) - 1))
        self.selected_index = self.library_selected_index
        self.status = f"Removed {name} from manga_list.json."
        self.render()

    def run_selected(self):
        if not self.manga_list:
            self.status = "No manga entries configured."
            self.render()
            return

        manga = self.manga_list[self.selected_index]
        manga_name = manga.get("name")
        manga_id = manga.get("id")
        if not manga_name or not manga_id:
            self.status = f"Invalid manga entry at index {self.selected_index}"
            self.render()
            return

        self.status = f"Running download for {manga_name}..."
        self.render()
        result = self.downloader.download_manga(manga_name, manga_id)
        if result == "skipped":
            self.status = f"{manga_name}: already on server, local copy removed."
        elif result:
            self.status = f"{manga_name}: download and transfer completed."
        else:
            self.status = f"{manga_name}: failed. Check activity log."
        self.logger.info("-" * 50)
        self.render()

    def on_batch_progress(self, phase, index, total, manga_name, result):
        if phase == "starting":
            self.status = f"Download all: {index}/{total} running {manga_name}..."
        else:
            if result == "skipped":
                suffix = "skipped"
            elif result:
                suffix = "done"
            else:
                suffix = "failed"
            self.status = f"Download all: {index}/{total} finished {manga_name} ({suffix})"
        self.render()

    def run_all(self):
        self.status = f"Running download for all {len(self.manga_list)} manga..."
        self.render()
        summary = process_batch(
            self.manga_list,
            self.downloader,
            self.logger,
            progress_callback=self.on_batch_progress,
            notify_summary=True,
        )
        self.status = (
            f"Download all complete: {summary.successful} transferred, "
            f"{summary.skipped} skipped, {summary.failed} failed."
        )
        self.render()

    def loop(self, screen):
        self.screen = screen
        curses.curs_set(0)
        self.screen.keypad(True)
        self.run_diagnostics()
        self.render()

        while True:
            key = self.screen.getch()
            if key in (ord("q"), ord("Q")):
                break
            if self.mode == "library" and key in (ord("d"), ord("D")):
                self.run_diagnostics()
                continue
            if self.mode == "library" and key in (ord("x"), ord("X")):
                self.remove_selected()
                continue
            if key in (ord("s"), ord("S")):
                self.search_titles()
                continue
            if self.mode == "search" and key in (ord("b"), ord("B"), 27):
                self.status = "Returned to your configured manga list."
                self.set_mode("library")
                self.render()
                continue
            if key in (ord("a"), ord("A")):
                if self.mode == "library":
                    self.run_all()
                continue
            if key in (curses.KEY_UP, ord("k")):
                self.selected_index = max(0, self.selected_index - 1)
                self.render()
                continue
            if key in (curses.KEY_DOWN, ord("j")):
                self.selected_index = min(max(0, len(self.active_items()) - 1), self.selected_index + 1)
                self.render()
                continue
            if key in (10, 13, curses.KEY_ENTER):
                if self.mode == "search":
                    self.add_selected_search_result()
                else:
                    self.run_selected()
