#!/usr/bin/env python3
"""Copy only new/newer Switch packages into the organized Y: library."""
import argparse
import re
import shutil
from pathlib import Path

import organize_switch_roms


PACKAGE_EXTENSIONS = {".nsp", ".xci"}
TITLE_ID_RE = re.compile(r"(?i)(01[0-9a-f]{14})")
VERSION_RE = re.compile(r"(?i)\[v(\d+)\]|(?:^|[_ ])v(\d{5,})")
BASE_TITLES = {
    "0100152000022000": "Mario Kart 8 Deluxe",
    "0100504028B7A000": "Punch Monkey Revenge",
    "010056B015FE8000": "NieR:Automata The End of YoRHa Edition",
    "01005EA01C0FC000": "SONIC X SHADOW GENERATIONS",
    "01005FF002E2A000": "Rayman Legends Definitive Edition",
    "01006560184E6000": "Mortal Kombat 1",
    "01007B600D5BC000": "Devil May Cry 3 Special Edition",
    "010092A0172E4000": "It Takes Two",
    "0100B99019412000": "Mario vs. Donkey Kong",
    "010073401175E000": "Crash Bandicoot 4: It's About Time",
    "0100BEE017FC0000": "Just Dance 2025 Edition",
    "0100E1400BA96000": "Darksiders Warmastered Edition",
    "0100F7E00C70E000": "Hogwarts Legacy",
    "0100F8F014190000": "Darksiders III",
    "0100FD8022DAA000": "Super Mario Galaxy 2",
    "0100FDE0228C6000": "Taxi Chaos 2",
}


def package_id(path):
    match = TITLE_ID_RE.search(path.name)
    return match.group(1).upper() if match else None


def package_version(path):
    matches = VERSION_RE.findall(path.name)
    values = [int(value) for pair in matches for value in pair if value]
    return max(values, default=0)


def base_id(value):
    number = int(value, 16)
    low = number & 0xFFF
    if low == 0:
        return value
    if low == 0x800:
        return f"{number - 0x800:016X}"
    return f"{number - 0x1000 - low:016X}"


def package_kind(value):
    low = int(value, 16) & 0xFFF
    if low == 0:
        return "Base Game"
    if low == 0x800:
        return "Updates"
    return "DLC"


def index_packages(root):
    indexed = {}
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.casefold() not in PACKAGE_EXTENSIONS:
            continue
        value = package_id(path)
        if value:
            indexed.setdefault(value, []).append(path)
    return indexed


def build_plan(source, destination):
    source_index = index_packages(source)
    destination_index = index_packages(destination)
    plan = []
    for value in sorted(set(source_index) - set(destination_index)):
        parent = base_id(value)
        title = BASE_TITLES.get(parent)
        if not title:
            continue
        # Keep only the highest-version package when the source contains two
        # revisions of the same Title ID (for example a superseded update).
        candidates = source_index[value]
        selected = max(candidates, key=lambda path: (package_version(path), path.stat().st_size))
        folder = destination / organize_switch_roms.safe_folder_name(title) / package_kind(value)
        plan.append((value, package_version(selected), selected, folder / selected.name))
    return plan


def validate_plan(source, destination, plan):
    source = source.resolve()
    destination = destination.resolve()
    targets = set()
    for _value, _version, old, new in plan:
        if not old.is_file() or source not in old.resolve().parents:
            raise FileNotFoundError(old)
        resolved = new.resolve()
        if destination not in resolved.parents:
            raise ValueError(f"Destination escapes library: {new}")
        key = str(resolved).casefold()
        if key in targets or new.exists():
            raise FileExistsError(new)
        targets.add(key)


def merge(source, destination, apply=False):
    source, destination = Path(source), Path(destination)
    if not source.is_dir() or not destination.is_dir():
        raise FileNotFoundError("Both source and destination must be available")
    plan = build_plan(source, destination)
    validate_plan(source, destination, plan)
    for value, version, old, new in plan:
        print(f"{value} v{version}: {old} -> {new}", flush=True)
        if apply:
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old, new)
    if apply:
        orphan = destination / "_Unmatched Content" / "Updates" / "Darksiders III [0100F8F014190800][v65536](nsw2u).nsp"
        if orphan.is_file():
            target = destination / "Darksiders III" / "Updates" / orphan.name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise FileExistsError(target)
            orphan.replace(target)
            print(f"Attached existing Darksiders III update: {target}", flush=True)
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(r"D:\SWITCHROMS"))
    parser.add_argument("--destination", type=Path, default=Path(r"Y:\SWITCHROMS"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    plan = merge(args.source, args.destination, apply=args.apply)
    print(f"{'Copied' if args.apply else 'Planned'} {len(plan)} packages ({sum(old.stat().st_size for _id, _v, old, _new in plan) / 1024**3:.2f} GB)")
