import json


def save_manga_list(path, manga_list):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manga_list, handle, indent=2)
        handle.write("\n")


def add_manga_entry(path, manga_list, title):
    title_id = str(title.title_id)
    for existing in manga_list:
        if str(existing.get("id")) == title_id:
            return False

    manga_list.append({"name": title.name, "id": title_id})
    manga_list.sort(key=lambda entry: entry.get("name", "").casefold())
    save_manga_list(path, manga_list)
    return True


def update_manga_entry(path, manga_list, index, *, name=None, title_id=None):
    if index < 0 or index >= len(manga_list):
        raise IndexError("Manga index out of range")

    entry = manga_list[index]
    new_name = (name if name is not None else entry.get("name", "")).strip()
    new_id = str(title_id if title_id is not None else entry.get("id", "")).strip()

    if not new_name:
        raise ValueError("Manga name cannot be empty")
    if not new_id.isdigit():
        raise ValueError("Manga title ID must be numeric")

    for other_index, existing in enumerate(manga_list):
        if other_index == index:
            continue
        if str(existing.get("id")) == new_id:
            raise ValueError(f"A manga entry with ID {new_id} already exists")

    entry["name"] = new_name
    entry["id"] = new_id
    manga_list.sort(key=lambda item: item.get("name", "").casefold())
    save_manga_list(path, manga_list)


def remove_manga_entry(path, manga_list, index):
    if index < 0 or index >= len(manga_list):
        raise IndexError("Manga index out of range")

    removed = manga_list.pop(index)
    save_manga_list(path, manga_list)
    return removed
