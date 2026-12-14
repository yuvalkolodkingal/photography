#!/usr/bin/env python3
"""Assemble the website from the content folder.

Reads content/photos, content/categories and content/home.json (the files the
editor changes), adds the camera details already in metadata/catalog.json, makes
the large and preview images for any newly uploaded photo, and writes the
finished site to the output folder.

Usage: python scripts/build_site.py [--out _site]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
MASTER = 3840
PREVIEW = 1200
AUTHOR = "Yuval Kolodkin-Gal"
COPY = ["index.html", "gallery.html", "assets", ".nojekyll", "previews", "photos",
        "by-camera", "by-category", "by-resolution", "by-year", "metadata"]


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "unknown"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def stem(ref) -> str:
    """content/photos/some-photo.json -> some-photo"""
    return Path(str(ref or "")).stem


def clean(path: str) -> str:
    return str(path or "").strip().lstrip("/")


def exif_of(im: Image.Image) -> dict:
    try:
        e = im.getexif()
        ex = e.get_ifd(0x8769)
    except Exception:
        return {}
    out = {"model": e.get(272), "lens": ex.get(0xA434), "iso": ex.get(0x8827),
           "f_number": float(ex[0x829D]) if 0x829D in ex else None,
           "exposure": str(float(ex[0x829A])) if 0x829A in ex else None,
           "focal_mm": float(ex[0x920A]) if 0x920A in ex else None,
           "datetime": ex.get(0x9003) or e.get(306)}
    out = {k: (v.strip("\x00 ").strip() if isinstance(v, str) else v) for k, v in out.items()}
    return {k: v for k, v in out.items() if v not in (None, "")}


def process_upload(src: Path, slug: str, out: Path) -> dict:
    """Make the 3840 px image and the 1200 px preview for a new photo."""
    with Image.open(src) as raw:
        ex = exif_of(raw)
        im = ImageOps.exif_transpose(raw).convert("RGB")
    original = im.size
    if max(im.size) > MASTER:
        im.thumbnail((MASTER, MASTER), Image.LANCZOS)
    rel = src.relative_to(ROOT).with_suffix(".jpg").as_posix()
    dst = out / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() not in (".jpg", ".jpeg") and (out / src.relative_to(ROOT)).exists():
        (out / src.relative_to(ROOT)).unlink()
    im.save(dst, quality=92, optimize=True, progressive=True)
    pv = im.copy()
    pv.thumbnail((PREVIEW, PREVIEW), Image.LANCZOS)
    (out / "previews").mkdir(parents=True, exist_ok=True)
    pv.save(out / "previews" / f"{slug}.jpg", quality=85, optimize=True, progressive=True)
    return {"master": rel, "preview": f"previews/{slug}.jpg", "width": im.size[0], "height": im.size[1],
            "original_size": list(original), "original_megapixels": round(original[0] * original[1] / 1e6, 1),
            "exif": ex}


def photos(out: Path, known: dict) -> list[dict]:
    result = []
    for f in sorted((CONTENT / "photos").glob("*.json")):
        c = read(f)
        slug = f.stem
        image = clean(c.get("image"))
        src = ROOT / image
        base = known.get(image)
        if base:
            p = dict(base)
        elif image and src.is_file():
            p = process_upload(src, slug, out)
        else:
            print(f"skipped {f.name}: image not found ({image or 'none'})")
            continue
        ex = p.get("exif") or {}
        camera_name = (c.get("camera") or "").strip() or ex.get("model") or p.get("camera_name") or "Unknown camera"
        date = str(c.get("date") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            dt = str(ex.get("datetime") or "")
            date = dt[:10].replace(":", "-") if re.match(r"\d{4}:\d{2}:\d{2}", dt) else p.get("date", "unknown") if base else "unknown"
        p.update({
            "slug": slug,
            "title": (c.get("title") or "").strip() or slug.replace("-", " ").capitalize(),
            "description": (c.get("description") or "").strip(),
            "category": (c.get("subject") or "").strip().lower(),
            "group": stem(c.get("category")),
            "date": date,
            "camera": p.get("camera") if base and not c.get("camera") else slugify(camera_name),
            "camera_name": camera_name,
            "photographer": AUTHOR,
        })
        p["orientation"] = "portrait" if p["height"] > p["width"] else "landscape"
        result.append(p)
    return result


def categories() -> list[dict]:
    cats = []
    for f in (CONTENT / "categories").glob("*.json"):
        c = read(f)
        cats.append({"id": f.stem, "name": (c.get("name") or f.stem).strip(), "cover": stem(c.get("cover")),
                     "order": c.get("order") if isinstance(c.get("order"), (int, float)) else 999})
    cats.sort(key=lambda c: (c["order"], c["name"].lower()))
    return [{k: c[k] for k in ("id", "name", "cover")} for c in cats]


def fill(page: str, key: str, inner: str) -> str:
    pattern = re.compile(r'(<(\w+)[^>]*\sdata-cms="%s"[^>]*>)(.*?)(</\2>)' % re.escape(key), re.S)
    return pattern.sub(lambda m: m.group(1) + inner + m.group(4), page, count=1)


def render_home(page: str, home: dict, by_slug: dict) -> str:
    esc = lambda s: html.escape(str(s or ""), quote=False)
    for key in ("hero_eyebrow", "hero_heading", "hero_text", "hero_caption", "feature_heading",
                "feature_text", "feature_caption", "categories_note", "contact_note"):
        if key in home:
            page = fill(page, key, esc(home[key]))
    if "about" in home:
        lines = [l for l in home["about"] if str(l).strip()]
        page = fill(page, "about", "".join(f"\n        <span>{esc(l)}</span>" for l in lines) + "\n      ")
    if "details" in home:
        rows = [d for d in home["details"] if isinstance(d, dict) and (d.get("label") or d.get("value"))]
        page = fill(page, "details", "".join(f"\n      <div><dt>{esc(d.get('label'))}</dt><dd>{esc(d.get('value'))}</dd></div>" for d in rows) + "\n    ")
    hero = by_slug.get(stem(home.get("hero_photo")))
    if hero:
        alt = (home.get("hero_alt") or "").strip() or hero["title"] + (f". {hero['description']}" if hero.get("description") else "")
        tag = (f'<img data-cms-photo="hero" src="{hero["preview"]}"\n'
               f'           srcset="{hero["preview"]} 1200w, {hero["master"]} {max(hero["width"], hero["height"])}w"\n'
               f'           sizes="100vw" width="{hero["width"]}" height="{hero["height"]}"\n'
               f'           alt="{html.escape(alt)}" fetchpriority="high">')
        page = re.sub(r'<img[^>]*data-cms-photo="hero"[^>]*>', lambda m: tag, page, count=1, flags=re.S)
    return page


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="_site")
    out = (ROOT / ap.parse_args().out).resolve()
    if out == ROOT or ROOT not in out.parents:
        raise SystemExit("--out must be a folder inside the repository")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in COPY:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, out / name, ignore=shutil.ignore_patterns(".gitkeep"))
        elif src.exists():
            shutil.copy2(src, out / name)

    catalog = read(ROOT / "metadata" / "catalog.json")["photos"]
    known = {p["master"]: p for p in catalog}
    items = photos(out, known)
    cats = categories()
    home = read(CONTENT / "home.json") if (CONTENT / "home.json").exists() else {}
    by_slug = {p["slug"]: p for p in items}
    site = {
        "categories": cats,
        "selected": [s for s in map(stem, home.get("selected") or []) if s in by_slug],
        "feature": stem(home.get("feature_photo")),
    }
    (out / "data.js").write_text(
        "const CATALOG=" + json.dumps(items, ensure_ascii=False, default=str) + ";\n"
        "const SITE_DATA=" + json.dumps(site, ensure_ascii=False) + ";\n", encoding="utf-8")
    index = out / "index.html"
    index.write_text(render_home(index.read_text(encoding="utf-8"), home, by_slug), encoding="utf-8")
    print(f"built {len(items)} photos in {len(cats)} categories into {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
