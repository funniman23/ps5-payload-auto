#!/usr/bin/env python3
"""Rebuild payloads.json for PS5 Payload Manager from latest GitHub releases."""
import hashlib
import io
import json
import os
import re
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone

TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
# Pinned to v0.1.4 (ElKerninoStuff 0.1.4 = 0.1.3 + eymenhuda fastrace PR #17).
# Upstream issue #14 (0.1.3 retail-game KP) is still open; keep pin explicit.
KSTUFF_PIN = "v0.1.4"
OWNER = "funniman23"
REPO = "ps5-payload-auto"
BRANCH = "main"
RAW_BASE = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}"
HDRS = {
    "User-Agent": "ps5-payload-auto-catalog",
    "Accept": "application/vnd.github+json",
}
if TOKEN:
    HDRS["Authorization"] = "Bearer " + TOKEN


def api(path):
    req = urllib.request.Request("https://api.github.com" + path, headers=HDRS)
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ps5-payload-auto-catalog"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def latest_release(repo):
    rels = api(f"/repos/{repo}/releases?per_page=30")
    rels = [r for r in rels if not r.get("draft") and r.get("published_at")]
    rels.sort(key=lambda r: r["published_at"], reverse=True)
    if not rels:
        raise RuntimeError(f"no releases for {repo}")
    return rels[0]


def latest_stable_release(repo):
    rels = api(f"/repos/{repo}/releases?per_page=30")
    rels = [r for r in rels if not r.get("draft") and not r.get("prerelease") and r.get("published_at")]
    rels.sort(key=lambda r: r["published_at"], reverse=True)
    if not rels:
        raise RuntimeError(f"no stable releases for {repo}")
    return rels[0]


def release_date(rel):
    return rel["published_at"][:10]


def date_version(rel):
    dt = datetime.strptime(rel["published_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return dt.strftime("%Y.%m.%d.%H%M")


def clean_tag(tag):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", tag or "latest")


def pick_elf_asset(rel, preferred):
    assets = rel.get("assets", [])
    for a in assets:
        if a.get("name") == preferred:
            return a
    for a in assets:
        if a.get("name", "").lower().endswith(".elf"):
            return a
    return None


def main():
    os.makedirs("files", exist_ok=True)
    payloads = []

    # --- ElKerninoStuff (Fenix46/kstuff-ng-14.xx) ---
    if KSTUFF_PIN:
        rel = api(f"/repos/Fenix46/kstuff-ng-14.xx/releases/tags/{KSTUFF_PIN}")
    else:
        rel = latest_release("Fenix46/kstuff-ng-14.xx")
    tag = rel["tag_name"]
    asset = pick_elf_asset(rel, "kstuff.elf")
    if not asset:
        raise RuntimeError("ElKerninoStuff release has no .elf asset")
    digest = asset.get("digest") or ""
    if digest.startswith("sha256:"):
        checksum = digest.split(":", 1)[1]
    else:
        checksum = sha256_bytes(fetch(asset["browser_download_url"]))
    payloads.append({
        "id": "elkerninostuff",
        "name": "ElKerninoStuff",
        "filename": f"ElKerninoStuff_{clean_tag(tag)}.elf",
        "url": asset["browser_download_url"],
        "description": f"ElKerninoStuff {tag} — Fenix46 kstuff-ng for PS5 14.xx no-TF (FPKG/FSELF, 14.00–14.42 profiles, fastrace PR #17)" + (" [pinned]" if KSTUFF_PIN else ""),
        "version": tag,
        "last_update": release_date(rel),
        "category": "Kernel & FPKG",
        "checksum": checksum,
        "author": "Fenix46",
        "source": "https://github.com/Fenix46/kstuff-ng-14.xx/releases",
        "details_url": "https://raw.githubusercontent.com/Fenix46/kstuff-ng-14.xx/main/README.md",
    })

    # --- kstuff-ng-fastrace (eymenhuda) ---
    rel = latest_stable_release("eymenhuda/kstuff-ng-fastrace")
    tag = rel["tag_name"]
    asset = pick_elf_asset(rel, "kstuff-ng-fastrace.elf")
    if not asset:
        raise RuntimeError("kstuff-ng-fastrace release has no .elf asset")
    digest = asset.get("digest") or ""
    if digest.startswith("sha256:"):
        checksum = digest.split(":", 1)[1]
    else:
        checksum = sha256_bytes(fetch(asset["browser_download_url"]))
    m = re.search(r"(\d+(?:\.\d+)+)", tag)
    ver = ("v" + m.group(1)) if m else tag
    payloads.append({
        "id": "kstuff-fastrace",
        "name": "kstuff-ng-fastrace",
        "filename": f"kstuff-ng-fastrace_{clean_tag(ver)}.elf",
        "url": asset["browser_download_url"],
        "description": f"kstuff-ng-fastrace {ver} - fast-race fork of ElKerninoStuff v0.1.3 (PS5 14.00-14.42, ~20s FPKG install)",
        "version": ver,
        "last_update": release_date(rel),
        "category": "Kernel & FPKG",
        "checksum": checksum,
        "author": "eymenhuda",
        "source": "https://github.com/eymenhuda/kstuff-ng-fastrace/releases",
        "details_url": "https://raw.githubusercontent.com/eymenhuda/kstuff-ng-fastrace/main/README.md",
    })

    # --- ShadowMountPlus (drakmor) ---
    rel = latest_release("drakmor/ShadowMountPlus")
    tag = clean_tag(rel["tag_name"])
    asset = pick_elf_asset(rel, "shadowmountplus.elf")
    if asset:
        data = fetch(asset["browser_download_url"])
        checksum = sha256_bytes(data)
    else:
        zassets = [a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".zip")]
        if not zassets:
            raise RuntimeError("ShadowMountPlus release has neither .elf nor .zip asset")
        zdata = fetch(zassets[0]["browser_download_url"])
        zf = zipfile.ZipFile(io.BytesIO(zdata))
        names = [n for n in zf.namelist() if n.lower().endswith(".elf") and "shadowmount" in n.lower()]
        if not names:
            names = [n for n in zf.namelist() if n.lower().endswith(".elf")]
        if not names:
            raise RuntimeError("ShadowMountPlus zip contains no .elf")
        data = zf.read(names[0])
        checksum = sha256_bytes(data)
    outname = f"ShadowMountPlus_{tag}.elf"
    with open(os.path.join("files", outname), "wb") as f:
        f.write(data)
    # prune older ShadowMountPlus copies from files/
    for name in os.listdir("files"):
        if name.startswith("ShadowMountPlus_") and name.endswith(".elf") and name != outname:
            os.remove(os.path.join("files", name))
    payloads.append({
        "id": "shadowmountplus",
        "name": "ShadowMountPlus",
        "filename": outname,
        "url": f"{RAW_BASE}/files/{outname}",
        "description": f"ShadowMountPlus {rel['tag_name']} — game mounting, install queue, DLC/update management and backports for jailbroken PS5 14.xx",
        "version": date_version(rel),
        "last_update": release_date(rel),
        "category": "Game Management",
        "checksum": checksum,
        "author": "drakmor",
        "source": "https://github.com/drakmor/ShadowMountPlus/releases",
        "details_url": "https://raw.githubusercontent.com/drakmor/ShadowMountPlus/main/README.md",
    })

    catalog = {
        "name": "funniman auto (ElKerninoStuff + SMP)",
        "payloads": payloads,
    }
    with open("payloads.json", "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2)
        f.write("\n")
    print(json.dumps(catalog, indent=2))


if __name__ == "__main__":
    main()
