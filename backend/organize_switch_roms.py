#!/usr/bin/env python3
"""Arrange Switch packages into Game/Base Game/Updates/DLC directories."""
import argparse
import re
from pathlib import Path

import sync_switch


def safe_folder_name(title):
    """Keep the display title in the database while using a Windows-safe directory name."""
    value = title.translate(str.maketrans({'<': '-', '>': '-', ':': ' - ', '"': "'", '/': '-', '\\': '-', '|': '-', '?': '', '*': ''}))
    return re.sub(r"\s+", " ", value).strip().rstrip('.')


def build_plan(source):
    games, unmatched = sync_switch.scan_packages(source)
    moves = []
    for game in games:
        game_root = source / safe_folder_name(game["title"])
        moves.append((game["base"], game_root / "Base Game" / game["base"].name))
        for kind, path in game["content"]:
            child = "Updates" if kind == "patch" else "DLC"
            moves.append((path, game_root / child / path.name))
    for path in unmatched:
        child = "Updates" if sync_switch.package_kind(path) == "patch" else "DLC"
        moves.append((path, source / "_Unmatched Content" / child / path.name))
    for path in source.iterdir():
        if path.is_file() and path.suffix.casefold() == ".zip" and (
            "firmware" in path.name.casefold() or "key" in path.name.casefold()
        ):
            moves.append((path, source / "_System" / path.name))
    return [(old, new) for old, new in moves if old != new]


def validate_plan(source, moves):
    source = source.resolve()
    destinations = set()
    for old, new in moves:
        if not old.is_file():
            raise FileNotFoundError(old)
        resolved = new.resolve()
        if source != resolved and source not in resolved.parents:
            raise ValueError(f"Destination escapes source root: {new}")
        key = str(resolved).casefold()
        if key in destinations:
            raise FileExistsError(f"Duplicate destination: {new}")
        destinations.add(key)
        if new.exists() and old.resolve() != new.resolve():
            raise FileExistsError(f"Destination already exists: {new}")


def organize(source, apply=False):
    source = Path(source)
    if not source.is_dir():
        raise FileNotFoundError(source)
    moves = build_plan(source)
    validate_plan(source, moves)
    for old, new in moves:
        print(f"{old} -> {new}")
        if apply:
            new.parent.mkdir(parents=True, exist_ok=True)
            old.replace(new)
    if apply:
        # Remove only empty legacy directories; package files are never deleted.
        directories = sorted((p for p in source.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True)
        for directory in directories:
            try:
                directory.rmdir()
            except OSError:
                pass
    return len(moves)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=sync_switch.DEFAULT_SOURCE)
    parser.add_argument("--apply", action="store_true", help="perform the validated moves")
    args = parser.parse_args()
    count = organize(args.source, apply=args.apply)
    print(f"{'Moved' if args.apply else 'Planned'} {count} files")
