#!/usr/bin/env python3
"""Synchronize PS5 archive folders into the PS5 GameShelf page.

The Y: drive contains setup/archive data, not installed PC games. The source
folder is linked for integrity checks and browsing, but no executable is set,
so these entries are never counted as installed PC games.
"""
import argparse
import json
import os
import re
import sqlite3
import subprocess
import urllib.request
from pathlib import Path


BASE_DIR = Path(__file__).parent
DEFAULT_SOURCE = Path(r"Y:\PS5")
TITLE_FOLDER_RE = re.compile(r"^(PPSA\d{5})-\[(.+)\]$", re.IGNORECASE)
TITLE_ID_RE = re.compile(r"PPSA\d{5}", re.IGNORECASE)
TITLE_OVERRIDES = {
    "PPSA01532": "Assassin's Creed Valhalla",
    "PPSA01467": "Marvel's Spider-Man Remastered",
    "PPSA01748": "Marvel's Guardians of the Galaxy",
    "PPSA02225": "Ghost of Tsushima Director's Cut",
    "PPSA02343": "It Takes Two",
    "PPSA02433": "Crash Bandicoot 4: It's About Time",
    "PPSA02530": "PRAGMATA",
    "PPSA02740": "Judgment",
    "PPSA03671": "Marvel's Wolverine",
    "PPSA03775": "Lost Judgment",
    "PPSA05398": "Destroy All Humans! 2 - Reprobed",
    "PPSA06774": "ARMORED CORE VI FIRES OF RUBICON",
    "PPSA07230": "Assassin's Creed Mirage",
    "PPSA07631": "SAROS",
    "PPSA08260": "Star Wars Outlaws",
    "PPSA08338": "Marvel's Spider-Man 2",
    "PPSA08329": "God of War Ragnarok",
    "PPSA09518": "WUCHANG: Fallen Feathers",
    "PPSA10737": "Little Nightmares Enhanced Complete Edition",
    "PPSA10595": "TEKKEN 8",
    "PPSA11386": "007 First Light",
    "PPSA15368": "Contra: Operation Galuga",
    "PPSA17232": "Sniper Elite: Resistance",
    "PPSA17525": "Gears of War: Reloaded",
    "PPSA17597": "Sonic X Shadow Generations",
    "PPSA18054": "STAR WARS Zero Company",
    "PPSA20396": "Assassin's Creed Shadows",
    "PPSA21564": "Astro Bot",
    "PPSA23126": "Palworld",
    "PPSA24913": "ACE COMBAT 8: WINGS OF THEVE",
    "PPSA25642": "Clive Barker's Hellraiser: Revival",
    "PPSA27836": "Onimusha: Way of the Sword",
    "PPSA28183": "Assassin's Creed Black Flag Resynced",
    "PPSA29343": "Beast of Reincarnation Digital Deluxe Edition",
    "PPSA34547": "Control Resonant",
    "PPSA26344": "Ghost of Yotei",
    "PPSA31291": "Tekken 3",
    "PPSA31246": "Resident Evil Requiem",
    "PPSA31371": "Tekken 5: Dark Resurrection",
}
STEAM_APP_IDS = {
    "PPSA01532": "2208920",
    "PPSA01467": "1817070",
    "PPSA01748": "1088850",
    "PPSA02225": "2215430",
    "PPSA02100": "1332010",
    "PPSA02182": "315210",
    "PPSA02343": "1426210",
    "PPSA02433": "1378990",
    "PPSA02530": "3357650",
    "PPSA02740": "2058180",
    "PPSA03775": "2058190",
    "PPSA05398": "1266700",
    "PPSA06774": "1888160",
    "PPSA07230": "3035570",
    "PPSA08260": "2842040",
    "PPSA08338": "2651280",
    "PPSA08329": "2322010",
    "PPSA09518": "2277560",
    "PPSA10595": "1778820",
    "PPSA10737": "424840",
    "PPSA11386": "3768760",
    "PPSA15368": "2235020",
    "PPSA17232": "2169200",
    "PPSA17525": "2523720",
    "PPSA17597": "2513280",
    "PPSA18054": "2075800",
    "PPSA20396": "3159330",
    "PPSA23126": "1623730",
    "PPSA24913": "2288340",
    "PPSA25642": "1551980",
    "PPSA27836": "2638890",
    "PPSA28183": "3751950",
    "PPSA29343": "2001760",
    "PPSA34547": "3669870",
    "PPSA31246": "3764200",
    "Werewolf The Apocalypse": "679110",
}
PLAYSTATION_EXCLUSIVES = {
    "PPSA21564": {
        "description": (
            "The PS5 mothership has been wrecked and Astro's bot crew scattered across "
            "the galaxies. Explore more than 50 colorful planets, master playful new "
            "powers, and reunite with iconic heroes from across PlayStation history."
        ),
        "developer": "Team Asobi",
        "genres": "Action, Platformer",
        "release_date": "2024",
        "artwork_slug": "astro-bot",
        "artwork": {
            "hero_url": (
                "https://gmedia.playstation.com/is/image/SIEPDC/"
                "astro-bot-hero-desktop-01-en-23may24?$2400px$"
            ),
        },
        "screenshots": [
            "Astro-Bot-key-features-screenshot-02-en-24may24",
            "Astro-Bot-key-features-screenshot-04-en-24may24",
            "Astro-Bot-key-features-screenshot-05-en-24may24",
            "Astro-Bot-key-features-screenshot-06-en-24may24",
            "Astro-Bot-key-features-screenshot-07-en-24may24",
        ],
    },
    "PPSA03671": {
        "description": (
            "An original action-adventure from Insomniac Games. Logan rejoins Team X as "
            "Bolivar Trask kidnaps mutants, fighting across Canada, Japan, and Madripoor "
            "to confront his past and protect mutantkind."
        ),
        "developer": "Insomniac Games",
        "genres": "Action, Adventure",
        "release_date": "2026",
        "screenshots": [
            "marvels-wolverine-deathstrikefight-screenshot-02-en-15sept26",
            "marvels-wolverine-wheel-screenshot-09-en-15sept26",
            "marvels-wolverine-essex-screenshot-03-en-15sept26",
            "wolverine-screenshot-02-en-30sept25",
            "wolverine-screenshot-03-en-30sept25",
            "wolverine-screenshot-05-en-30sept25",
        ],
    },
    "PPSA07631": {
        "description": (
            "A dark sci-fi action adventure from Housemarque. Soltari enforcer Arjun "
            "Devraj searches for answers on the shape-shifting world of Carcosa beneath "
            "an ominous eclipse, returning stronger after each run."
        ),
        "developer": "Housemarque",
        "genres": "Action, Shooter",
        "release_date": "2026",
        "screenshots": [
            "saros-screenshot-08-en-14feb25",
            "saros-screenshot-04-en-14feb25",
            "saros-screenshot-06-en-14feb25",
            "saros-screenshot-02-en-14feb25",
            "saros-screenshot-09-en-14feb25",
            "saros-screenshot-07-en-14feb25",
        ],
    },
    "PPSA26344": {
        "description": (
            "Set 300 years after Ghost of Tsushima, this standalone adventure follows "
            "Atsu, a haunted mercenary hunting the six outlaws who killed her family "
            "across the rugged landscapes of 1600s northern Japan."
        ),
        "developer": "Sucker Punch Productions",
        "genres": "Action, Adventure",
        "release_date": "2025",
        "artwork_slug": "ghost-of-yotei",
        "artwork": {
            "cover_url": (
                "https://gmedia.playstation.com/is/image/SIEPDC/"
                "ghost-of-yotei-complete-edition-store-artwork-01-en-6aug26?$800px$"
            ),
            "hero_url": (
                "https://gmedia.playstation.com/is/image/SIEPDC/"
                "ghost-of-yotei-hero-desktop-01-ps5-en-27sept24?$2400px$"
            ),
            "logo_url": (
                "https://gmedia.playstation.com/is/image/SIEPDC/"
                "ghost-of-yotei-logo-dark-01-en-17oct24?$native--t$"
            ),
        },
        "screenshots": [
            "ghost-of-yotei-screenshot-01-en-04sep26",
            "ghost-of-yotei-screenshot-02-en-04sep26",
            "ghost-of-yotei-screenshot-03-en-04sep26",
            "ghost-of-yotei-screenshot-04-en-04sep26",
        ],
    },
}


def game_from_folder(folder: Path):
    match = TITLE_FOLDER_RE.match(folder.name)
    id_match = TITLE_ID_RE.search(folder.name)
    title_id = id_match.group(0).upper() if id_match else None
    if match:
        detected_title = match.group(2)
    elif id_match:
        detected_title = (folder.name[:id_match.start()] + " " + folder.name[id_match.end():])
        detected_title = re.sub(r"^[\s\-\[\]]+|[\s\-\[\]]+$", "", detected_title)
    else:
        detected_title = folder.name
    title = TITLE_OVERRIDES.get(title_id, detected_title)
    title = re.sub(r"\s+", " ", title).strip()
    return title_id, title


def folder_size(folder: Path):
    if os.name == "nt":
        result = subprocess.run(
            [
                "robocopy", str(folder), str(BASE_DIR / ".ps5-size-probe"),
                "/L", "/S", "/BYTES", "/XJ", "/R:0", "/W:0", "/NFL", "/NDL", "/NJH",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        match = re.search(r"^\s*Bytes\s*:\s*([\d,._]+)", result.stdout, re.MULTILINE | re.IGNORECASE)
        if match and result.returncode < 8:
            return int(re.sub(r"\D", "", match.group(1)))

    total = 0
    for root, _directories, files in os.walk(folder, onerror=lambda _error: None):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


def enrich_playstation_exclusive(db, game_id, title_id):
    """Save official PlayStation metadata and screenshots for non-Steam games."""
    media = PLAYSTATION_EXCLUSIVES.get(title_id)
    if not media:
        return 0
    db.execute(
        """UPDATE games SET description=?, developer=?, genres=?, release_date=?
           WHERE id=?""",
        (
            media["description"], media["developer"], media["genres"],
            media["release_date"], game_id,
        ),
    )
    artwork_stem = f"{game_id}-{media.get('artwork_slug')}" if media.get("artwork_slug") else str(game_id)
    artwork_paths = {
        "cover_url": (BASE_DIR / "static" / "covers" / f"{artwork_stem}.png", f"/covers/{artwork_stem}.png"),
        "hero_url": (BASE_DIR / "static" / "heroes" / f"{artwork_stem}.jpg", f"/heroes/{artwork_stem}.jpg"),
        "logo_url": (BASE_DIR / "static" / "logos" / f"{artwork_stem}.png", f"/logos/{artwork_stem}.png"),
    }
    for field, url in media.get("artwork", {}).items():
        destination, local_url = artwork_paths[field]
        if not destination.is_file():
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                destination.write_bytes(response.read())
        db.execute(f"UPDATE games SET {field}=? WHERE id=?", (local_url, game_id))
    existing = db.execute(
        "SELECT COUNT(*) FROM game_screenshots WHERE game_id=?", (game_id,)
    ).fetchone()[0]
    if existing:
        db.commit()
        return existing

    screenshot_dir = BASE_DIR / "static" / "screenshots" / str(game_id)
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    try:
        for position, asset in enumerate(media["screenshots"], 1):
            url = f"https://gmedia.playstation.com/is/image/SIEPDC/{asset}?$1600px$"
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            destination = screenshot_dir / f"{position}.jpg"
            with urllib.request.urlopen(request, timeout=30) as response:
                destination.write_bytes(response.read())
            saved.append(destination)
            db.execute(
                "INSERT INTO game_screenshots (game_id,path,position) VALUES (?,?,?)",
                (game_id, f"/screenshots/{game_id}/{position}.jpg", position),
            )
        db.commit()
    except Exception:
        db.rollback()
        for path in saved:
            path.unlink(missing_ok=True)
        raise
    return len(saved)


def sync(source=DEFAULT_SOURCE, db_path=BASE_DIR / "games.db", enrich_artwork=True, enrich_media=True):
    source = Path(source)
    if not source.is_dir():
        raise FileNotFoundError(f"PS5 archive folder is unavailable: {source}")
    folders = sorted((path for path in source.iterdir() if path.is_dir()), key=lambda p: p.name.casefold())
    grouped = {}
    for folder in folders:
        title_id, title = game_from_folder(folder)
        grouped.setdefault(title_id or title.casefold(), {"title_id": title_id, "title": title, "folders": []})["folders"].append(folder)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    new_count = updated_count = 0
    try:
        for group in grouped.values():
            title_id, title, game_folders = group["title_id"], group["title"], group["folders"]
            folder = game_folders[0]
            raw_paths = json.dumps([str(path) for path in game_folders], ensure_ascii=False)
            print(f"Scanning size: {title}", flush=True)
            size_bytes = sum(folder_size(path) for path in game_folders)
            row = db.execute(
                "SELECT id,cover_url FROM games WHERE platform='ps5' AND title=? COLLATE NOCASE",
                (title,),
            ).fetchone()
            if row:
                db.execute(
                    "UPDATE games SET size_bytes=?, raw_paths=?, folder_path=?, exe_path=NULL, updated_at=datetime('now') WHERE id=?",
                    (size_bytes, raw_paths, str(folder), row[0]),
                )
                game_id = row[0]
                updated_count += 1
            else:
                game_id = db.execute(
                    "INSERT INTO games (platform,title,size_bytes,raw_paths,folder_path,status) VALUES ('ps5',?,?,?,?,'backlog')",
                    (title, size_bytes, raw_paths, str(folder)),
                ).lastrowid
                new_count += 1
            db.commit()
            if enrich_artwork and not (row and row[1]):
                print(f"Fetching artwork: {title}", flush=True)
                import app
                try:
                    app.apply_title(db, game_id, title, "ps5")
                except Exception as error:
                    print(f"Artwork warning for {title}: {error}", flush=True)
            app_id = STEAM_APP_IDS.get(title_id or title)
            if enrich_media and app_id:
                db.execute("UPDATE games SET steam_app_id=? WHERE id=?", (app_id, game_id))
                db.commit()
                media = db.execute(
                    "SELECT description,trailer_url,(SELECT COUNT(*) FROM game_screenshots WHERE game_id=?) AS shots FROM games WHERE id=?",
                    (game_id, game_id),
                ).fetchone()
                import app
                try:
                    if not media["description"]:
                        app.refresh_steam_release_year(db, game_id, title)
                    if not media["shots"]:
                        app.refresh_steam_screenshots(db, game_id)
                    if not media["trailer_url"]:
                        app.refresh_steam_microtrailer(db, game_id)
                except Exception as error:
                    print(f"Media warning for {title}: {error}", flush=True)
            elif enrich_media and title_id in PLAYSTATION_EXCLUSIVES:
                try:
                    print(f"Fetching official PlayStation media: {title}", flush=True)
                    enrich_playstation_exclusive(db, game_id, title_id)
                except Exception as error:
                    print(f"Media warning for {title}: {error}", flush=True)
            print(f"{game_id}\t{title_id or '-'}\t{title}\t{size_bytes}\t{folder}", flush=True)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    return len(grouped), new_count, updated_count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--db", type=Path, default=BASE_DIR / "games.db")
    parser.add_argument("--no-artwork", action="store_true", help="skip artwork lookup")
    parser.add_argument("--no-media", action="store_true", help="skip descriptions, screenshots, and trailers")
    arguments = parser.parse_args()
    total, added, updated = sync(
        arguments.source,
        arguments.db,
        enrich_artwork=not arguments.no_artwork,
        enrich_media=not arguments.no_media,
    )
    print(f"PS5 sync complete: {total} folders, {added} added, {updated} refreshed")
