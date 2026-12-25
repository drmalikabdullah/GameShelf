#!/usr/bin/env python3
"""Index Nintendo Switch base games, updates, and DLC from Y:\\SWITCHROMS.

Package files are never renamed, moved, or modified. One GameShelf row is
created per base game; update and DLC packages are attached as bonus_content.
Official metadata and gallery images come from Nintendo product pages.
"""
import argparse
import html
import json
import re
import sqlite3
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


BASE_DIR = Path(__file__).parent
DEFAULT_SOURCE = Path(r"Y:\SWITCHROMS")
PACKAGE_EXTENSIONS = {".nsp", ".xci"}
TITLE_ID_RE = re.compile(r"\[([0-9A-F]{16})\]", re.IGNORECASE)
VERSION_RE = re.compile(r"\[(v[^\]]+)\]|\b(v\d+)\b", re.IGNORECASE)

# Display names, known base Title IDs, and Nintendo's official product pages.
CATALOG = {
    "Bayonetta 2": (None, "bayonetta-2-switch"),
    "Bayonetta 3": (None, "bayonetta-3-switch"),
    "Crash Bandicoot N. Sane Trilogy": ("0100D1B006744000", "crash-bandicoot-n-sane-trilogy-switch"),
    "Crash Team Racing Nitro-Fueled": (None, "crash-team-racing-nitro-fueled-switch"),
    "Mario + Rabbids Kingdom Battle": (None, "mario-plus-rabbids-kingdom-battle-switch"),
    "Mario Tennis Aces": ("0100BDE00862A000", "mario-tennis-aces-switch"),
    "Marvel Ultimate Alliance 3: The Black Order": (None, "marvel-ultimate-alliance-3-the-black-order-switch"),
    "Prince of Persia: The Lost Crown": (None, "prince-of-persia-the-lost-crown-switch"),
    "Sonic Mania Plus": (None, "sonic-mania-switch"),
    "Super Smash Bros. Ultimate": ("01006A800016E000", "super-smash-bros-ultimate-switch"),
    "The Legend of Zelda: Breath of the Wild": ("01007EF00011E000", "the-legend-of-zelda-breath-of-the-wild-switch"),
    "The Legend of Zelda: Skyward Sword HD": ("01002DA013484000", "the-legend-of-zelda-skyward-sword-hd-switch"),
    "The Legend of Zelda: Tears of the Kingdom": ("0100F2C0115B6000", "the-legend-of-zelda-tears-of-the-kingdom-switch"),
    "Trek to Yomi": ("0100D77019324000", "trek-to-yomi-switch"),
    "Crash Bandicoot 4: It's About Time": ("010073401175E000", "crash-bandicoot-4-its-about-time-switch"),
    "Darksiders III": ("0100F8F014190000", "darksiders-iii-switch"),
    "Darksiders Warmastered Edition": ("0100E1400BA96000", "darksiders-warmastered-edition-switch"),
    "Devil May Cry 3 Special Edition": ("01007B600D5BC000", "devil-may-cry-3-special-edition-switch"),
    "Hogwarts Legacy": ("0100F7E00C70E000", "hogwarts-legacy-switch"),
    "It Takes Two": ("010092A0172E4000", "it-takes-two-switch"),
    "Just Dance 2025 Edition": ("0100BEE017FC0000", "just-dance-2025-edition-switch"),
    "Mario Kart 8 Deluxe": ("0100152000022000", "mario-kart-8-deluxe-switch"),
    "Mario vs. Donkey Kong": ("0100B99019412000", "mario-vs-donkey-kong-switch"),
    "Mortal Kombat 1": ("01006560184E6000", "mortal-kombat-1-switch"),
    "NieR:Automata The End of YoRHa Edition": ("010056B015FE8000", "nierautomata-the-end-of-yorha-edition-switch"),
    "Punch Monkey Revenge": ("0100504028B7A000", "punch-monkey-revenge-switch"),
    "Rayman Legends Definitive Edition": ("01005FF002E2A000", "rayman-legends-definitive-edition-switch"),
    "SONIC X SHADOW GENERATIONS": ("01005EA01C0FC000", "sonic-x-shadow-generations-switch"),
    "Super Mario Galaxy 2": ("0100FD8022DAA000", "super-mario-galaxy-2-switch"),
    "Taxi Chaos 2": ("0100FDE0228C6000", "taxi-chaos-2-switch"),
}

NAME_ALIASES = {
    "TOTK": "The Legend of Zelda: Tears of the Kingdom",
    "v-crash_bandicoot_4_its_about_time": "Crash Bandicoot 4: It's About Time",
}

# Official Nintendo-operated YouTube fallbacks for product pages without a
# directly hosted video asset. These document the source of the local trailer.
OFFICIAL_VIDEO_FALLBACKS = {
    "Crash Bandicoot N. Sane Trilogy": "https://www.youtube.com/watch?v=Y53JPo_2zLI",
    "Super Smash Bros. Ultimate": "https://www.youtube.com/watch?v=EXnbMp1yr1k",
}


def title_id(path):
    match = TITLE_ID_RE.search(path.name)
    return match.group(1).upper() if match else None


def base_id_for_content(value):
    """Return the application Title ID for an update/DLC Title ID."""
    if not value:
        return None
    number = int(value, 16)
    low = number & 0xFFF
    if low == 0x800:  # application update
        return f"{number - 0x800:016X}"
    # DLC uses the application ID plus 0x1000 and an item number.
    return f"{number - 0x1000 - low:016X}"


def package_kind(path):
    name = path.name.casefold()
    value = title_id(path)
    if "dlc" in name or "costume" in name or "challenger pack" in name or "spirit" in name or "fighters pass" in name:
        return "dlc"
    if "update" in name or re.search(r"(?:^|[_ ])v\d{5,}", name):
        return "patch"
    if value:
        suffix = int(value, 16) & 0xFFF
        if suffix == 0x800:
            return "patch"
        if suffix != 0:
            return "dlc"
    return "base"


def clean_base_title(path):
    stem = path.name
    while Path(stem).suffix.casefold() in PACKAGE_EXTENSIONS:
        stem = Path(stem).stem
    stem = re.sub(r"\s*\[[^\]]+\]", "", stem)
    stem = re.sub(r"\s*\((?:World|USA|Europe|En|Ja|Fr|De|Es|It|Pt|Zh|Ko|nsw2u)[^)]*\)", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"\s+", " ", stem).strip(" ._-")
    stem = re.sub(r"\s+v\d+(?:\.\d+)*$", "", stem, flags=re.IGNORECASE)
    if stem in NAME_ALIASES:
        return NAME_ALIASES[stem]
    normalized = stem.casefold().replace("_", " ")
    rules = (
        ("crash bandicoot n sane", "Crash Bandicoot N. Sane Trilogy"),
        ("crash team racing", "Crash Team Racing Nitro-Fueled"),
        ("marvel ultimate alliance 3", "Marvel Ultimate Alliance 3: The Black Order"),
        ("prince of persia", "Prince of Persia: The Lost Crown"),
        ("super smash bros", "Super Smash Bros. Ultimate"),
        ("breath of the wild", "The Legend of Zelda: Breath of the Wild"),
        ("skyward sword", "The Legend of Zelda: Skyward Sword HD"),
        ("crash bandicoot 4", "Crash Bandicoot 4: It's About Time"),
        ("just dance", "Just Dance 2025 Edition"),
    )
    for needle, title in rules:
        if needle in normalized:
            return title
    return stem


def normalized_name(value):
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def content_owner(path, games):
    value = title_id(path)
    parent = base_id_for_content(value)
    if parent:
        for game in games:
            if game["title_id"] == parent:
                return game
    if path.parent.name.casefold() in {"updates", "dlc"}:
        folder_title = path.parent.parent.name
        match = next((game for game in games if game["title"].casefold() == folder_title.casefold()), None)
        if match:
            return match
    name = normalized_name(path.name)
    aliases = {
        "supersmashbros": "Super Smash Bros. Ultimate",
        "princeofpersia": "Prince of Persia: The Lost Crown",
        "crashbandicoot4": "Crash Bandicoot 4: It's About Time",
        "breathofthewild": "The Legend of Zelda: Breath of the Wild",
        "mariotennis": "Mario Tennis Aces",
        "mariorabbids": "Mario + Rabbids Kingdom Battle",
        "trektoyomi": "Trek to Yomi",
    }
    for needle, title in aliases.items():
        if needle in name:
            return next((game for game in games if game["title"] == title), None)
    return None


def scan_packages(source):
    files = sorted(
        (path for path in source.rglob("*") if path.is_file() and path.suffix.casefold() in PACKAGE_EXTENSIONS),
        key=lambda path: str(path).casefold(),
    )
    base_files = [
        path for path in files
        if package_kind(path) == "base"
        and (path.parent == source or path.parent.name.casefold() == "base game")
    ]
    games = []
    for path in base_files:
        title = clean_base_title(path)
        known_id, slug = CATALOG.get(title, (title_id(path), None))
        games.append({"title": title, "title_id": title_id(path) or known_id, "slug": slug, "base": path, "content": []})
    unmatched = []
    for path in files:
        if path in base_files:
            continue
        owner = content_owner(path, games)
        if owner:
            owner["content"].append((package_kind(path), path))
        else:
            unmatched.append(path)
    return games, unmatched


def meta_content(page, key):
    pattern = rf'<meta[^>]+(?:property|name)=["\']{re.escape(key)}["\'][^>]+content=["\']([^"\']+)'
    match = re.search(pattern, page, re.IGNORECASE)
    if not match:
        pattern = rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']{re.escape(key)}["\']'
        match = re.search(pattern, page, re.IGNORECASE)
    return html.unescape(match.group(1)) if match else None


def official_metadata(slug):
    if not slug:
        return None
    url = f"https://www.nintendo.com/us/store/products/{slug}/"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 GameShelf"})
    with urllib.request.urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8", errors="replace")
    title = meta_content(page, "og:title")
    if not title or "Nintendo Official Site" not in title:
        return None
    description = meta_content(page, "og:description")
    cover = meta_content(page, "og:image")
    marker = f'"urlKey":"{slug}"'
    marker_at = page.find(marker)
    if marker_at >= 0:
        start = page.rfind('"Product:{', 0, marker_at)
        end = page.find('},"Product:{', marker_at)
        segment = page[max(0, start):end if end >= 0 else len(page)]
    else:
        segment = page
    release_matches = re.findall(r'"releaseDate":"(\d{4}-\d{2}-\d{2})', segment)
    developer_matches = re.findall(r'"softwareDeveloper":"([^"]+)', segment)
    genre_matches = re.findall(r'"genres":\[(.*?)\]', segment)
    genres = re.findall(r'"label":"([^"]+)"', genre_matches[-1]) if genre_matches else []
    nsuid_match = re.search(r'"nsuid":"([^"]+)"', segment)
    gallery_match = re.search(r'"productGallery":\[(.*?)\]', segment)
    assets = []
    if gallery_match:
        for public_id in re.findall(r'"publicId":"([^"]+)"[^}]+"resourceType":"image"', gallery_match.group(1)):
            asset = f"https://assets.nintendo.com/image/upload/q_auto/f_auto/dpr_2.0/{public_id}"
            if asset not in assets:
                assets.append(asset)
    videos = []
    for public_id in re.findall(r'"publicId":"/?([^"]+)"[^}]+"resourceType":"video"', segment):
        video = f"https://assets.nintendo.com/video/upload/q_auto/f_auto/{public_id}.mp4"
        if video not in videos:
            videos.append(video)
    return {
        "url": url,
        "description": description,
        "cover": cover,
        "release_date": release_matches[-1] if release_matches else None,
        "developer": html.unescape(developer_matches[-1]) if developer_matches else None,
        "genres": ", ".join(dict.fromkeys(genres)),
        "nsuid": nsuid_match.group(1) if nsuid_match else None,
        "assets": assets,
        "videos": videos,
    }


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 GameShelf"})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read(), response.headers.get_content_type()


def image_extension(content_type):
    return {"image/png": "png", "image/webp": "webp"}.get(content_type, "jpg")


def enrich_from_nintendo(db, game_id, slug):
    import app
    metadata = official_metadata(slug)
    if not metadata:
        return False
    db.execute(
        "UPDATE games SET platform_id=COALESCE(platform_id,?),description=?,release_date=?,developer=?,genres=?,notes=COALESCE(notes,?) WHERE id=?",
        (metadata["nsuid"], metadata["description"], metadata["release_date"], metadata["developer"], metadata["genres"], f'Official Nintendo page: {metadata["url"]}', game_id),
    )
    db.commit()
    if metadata["cover"]:
        data, media_type = download(metadata["cover"])
        app.save_cover(db, game_id, data, image_extension(media_type))
    gallery = [url for url in metadata["assets"] if url != metadata["cover"]][:6]
    screenshot_dir = BASE_DIR / "static" / "screenshots" / str(game_id)
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    db.execute("DELETE FROM game_screenshots WHERE game_id=?", (game_id,))
    for position, url in enumerate(gallery, 1):
        data, media_type = download(url)
        extension = image_extension(media_type)
        destination = screenshot_dir / f"{position}.{extension}"
        destination.write_bytes(data)
        db.execute(
            "INSERT INTO game_screenshots (game_id,path,position) VALUES (?,?,?)",
            (game_id, f"/screenshots/{game_id}/{destination.name}", position),
        )
        if position == 1:
            app.save_hero(db, game_id, data, extension)
    if metadata["videos"]:
        trailer_data, _media_type = download(metadata["videos"][0])
        trailer_path = BASE_DIR / "static" / "trailers" / f"{game_id}.mp4"
        trailer_path.parent.mkdir(parents=True, exist_ok=True)
        trailer_path.write_bytes(trailer_data)
        db.execute("UPDATE games SET trailer_url=? WHERE id=?", (f"/trailers/{game_id}.mp4", game_id))
    db.commit()
    return True


def archive_missing_games(db, active_ids):
    # Switch packages can live on an occasionally unavailable network drive.
    # Only archive during a successful explicit sync of the available source.
    import app
    rows = db.execute("SELECT * FROM games WHERE platform='switch'").fetchall()
    missing = [row for row in rows if row["id"] not in active_ids]
    for row in missing:
        db.execute("UPDATE bonus_content SET game_id=NULL WHERE game_id=?", (row["id"],))
        columns = ["original_id"] + app.ARCHIVE_COLUMNS
        db.execute(
            f"INSERT INTO deleted_games ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
            [row["id"]] + [row[column] for column in app.ARCHIVE_COLUMNS],
        )
        db.execute("DELETE FROM games WHERE id=?", (row["id"],))
    return len(missing)


def sync(source=DEFAULT_SOURCE, db_path=BASE_DIR / "games.db", enrich_media=True, prune_missing=True):
    source = Path(source)
    if not source.is_dir():
        raise FileNotFoundError(f"Switch archive folder is unavailable: {source}")
    games, unmatched = scan_packages(source)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    active_ids = set()
    added = updated = 0
    try:
        for game in games:
            content_size = sum(path.stat().st_size for _kind, path in game["content"])
            total_size = game["base"].stat().st_size + content_size
            raw_paths = [str(game["base"])] + [str(path) for _kind, path in game["content"]]
            # The NAS title folder ("<Title>/Base Game/<file>" -> "<Title>") is the
            # game's linked backup folder, the same as other shelves' folder_path.
            base_dir = game["base"].parent
            if base_dir.name.casefold() == "base game":
                folder_path = str(base_dir.parent)
            elif base_dir == source:
                folder_path = str(game["base"])
            else:
                folder_path = str(base_dir)
            row = db.execute("SELECT id,cover_url FROM games WHERE platform='switch' AND title=? COLLATE NOCASE", (game["title"],)).fetchone()
            if row:
                game_id = row["id"]
                db.execute(
                    "UPDATE games SET platform_id=?,size_bytes=?,raw_paths=?,folder_path=?,exe_path=NULL,updated_at=datetime('now') WHERE id=?",
                    (game["title_id"], total_size, json.dumps(raw_paths, ensure_ascii=False), folder_path, game_id),
                )
                updated += 1
            else:
                game_id = db.execute(
                    "INSERT INTO games (platform,platform_id,title,size_bytes,raw_paths,folder_path,status) VALUES ('switch',?,?,?,?,?,'backlog')",
                    (game["title_id"], game["title"], total_size, json.dumps(raw_paths, ensure_ascii=False), folder_path),
                ).lastrowid
                added += 1
            active_ids.add(game_id)
            db.execute("DELETE FROM bonus_content WHERE game_id=?", (game_id,))
            for kind, path in game["content"]:
                version = VERSION_RE.search(path.name)
                label = path.stem + (f" ({version.group(0)})" if version and version.group(0) not in path.stem else "")
                db.execute(
                    "INSERT INTO bonus_content (kind,title,size_bytes,raw_paths,game_id) VALUES (?,?,?,?,?)",
                    (kind, label, path.stat().st_size, json.dumps([str(path)], ensure_ascii=False), game_id),
                )
            db.commit()
            if enrich_media and game["slug"] and not (row and row["cover_url"]):
                print(f"Nintendo metadata: {game['title']}", flush=True)
                try:
                    enrich_from_nintendo(db, game_id, game["slug"])
                except Exception as error:
                    print(f"Metadata warning for {game['title']}: {error}", flush=True)
            print(f"{game_id}\t{game['title_id'] or '-'}\t{game['title']}\t{len(game['content'])} content packages", flush=True)
        archived = archive_missing_games(db, active_ids) if prune_missing else 0
        db.commit()
    finally:
        db.close()
    return len(games), added, updated, archived, unmatched


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--db", type=Path, default=BASE_DIR / "games.db")
    parser.add_argument("--no-media", action="store_true")
    parser.add_argument("--keep-missing", action="store_true")
    args = parser.parse_args()
    total, added, updated, archived, unmatched = sync(
        args.source, args.db, enrich_media=not args.no_media, prune_missing=not args.keep_missing
    )
    print(f"Switch sync complete: {total} games, {added} added, {updated} refreshed, {archived} archived")
    if unmatched:
        print(f"Unmatched content ({len(unmatched)}):")
        for path in unmatched:
            print(f"  {path}")
