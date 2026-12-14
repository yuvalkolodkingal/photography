# Photography

Original photographs by **Yuval Kolodkin-Gal**. All rights reserved. See [COPYRIGHT](COPYRIGHT).

The site is [`index.html`](index.html) (selected work, categories, about) and [`gallery.html`](gallery.html) (every photo, newest first, filterable by category). Styles and scripts live in `assets/`.

## Editing

Photos, categories and the home page text live in `content/` and are edited with [Pages CMS](https://app.pagescms.org) (sign in with GitHub, open this repository). The editor's setup is in [`.pages.yml`](.pages.yml).

```
content/photos/<slug>.json       one file per photo: image, title, description, category, date
content/categories/<id>.json     site categories: name, cover photo, order
content/home.json                home page text, selected work, featured photo
photos/uploads/                  photos added through the editor
```

Every push to `main` runs `scripts/build_site.py`, which makes the large and preview images for new uploads, reads camera details from the files, and publishes the site. To build it locally:

```
pip install pillow
python scripts/build_site.py      # writes _site/
```

## Browse

- [By camera](by-camera/README.md)
- [By category](by-category/README.md)
- [By original resolution](by-resolution/README.md)
- [By year](by-year/README.md)

## Layout

```
photos/<camera>/<year>/<slug>.jpg   3840 px masters (long edge)
previews/<slug>.jpg                 1200 px previews
metadata/catalog.json               one record per photo
```

`metadata/catalog.json` records the camera, date, category, original size and megapixels, resolution tier,
EXIF (where available) and a source checksum for each photo. When a camera or date could not be read from the
original file it is listed as `unknown`, and `camera_source` says how the camera was determined.

Resolution tiers describe the original capture: `full-res-20mp-plus`, `12mp-class`, `medium-4-10mp`,
`web-under-4mp`.

## Rebuilding

```
python scripts/build_catalog.py --wallpapers ../Wallpapers \
  --shoot 2026-11-13=/path/to/exports/final=/path/to/camera/jpegs
```
