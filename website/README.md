# website/ — the P8X project website

The project website is built from this repository's own documents with [MkDocs](https://www.mkdocs.org/) and the
[Material](https://squidfunk.github.io/mkdocs-material/) theme. The documents stay where they are; the site is
a readable view of them, with navigation and search.

| File | What |
|---|---|
| `home.md` | the visitor home page (the site's index) |
| `p8x-collage.jpg` | the home page's lead picture: the assembled-machine renders and the memory card (until there are photos of built boards), made by `make_collage.py` |
| `stage.py` | copies the documents the site uses into `stage/`, keeping their repository paths so the links between them work, and generates the extra pages; puts a picture at the top of each board's own, theory and KiCad pages: a photo (`hardware/<board>/photos/*.jpg`) when there is one, else its KiCad render, captioned as which |
| `hooks.py` | MkDocs hook: a link to a repository file that is not part of the site becomes a link to that file on GitHub (branch `main`); each board's Hardware menu gets a "KiCad board" item (its `kicad/README.md`, with the revision `hardware/KICAD-BOARDS.md` names); the build names any render older than its board |
| `mkdocs.yml` | the site: navigation, theme, Markdown extensions |
| `mkdocs-publish.yml` | `mkdocs.yml` + the Google Analytics tag (G-X7P96DTCNE); only the published build carries it |
| `requirements.txt` | the Python packages, pinned |
| `build.sh` | stage + build (installs the packages into `venv/` on the first run, which needs the network) |

    website/build.sh            build into website/site/
    website/build.sh serve      ... and serve it at http://127.0.0.1:8766 (Ctrl-C stops it)
    website/build.sh publish    the build to publish (with Google Analytics)

`venv/`, `stage/` and `site/` are rebuilt each time and not committed. Previews leave the analytics tag out, so
looking at the site locally is not counted as a visit.

**Publishing.** `.github/workflows/website.yml` runs on every push to `main` (or by hand: Actions -> website -> Run
workflow): it builds `website/build.sh publish` on GitHub's machine, so every push proves the site builds. Its
deploy job runs only when the repository variable `PAGES_DEPLOY` is `true` (Settings -> Secrets and variables ->
Actions -> Variables), with Pages on (Settings -> Pages -> Source: GitHub Actions); with the variable unset or
anything else, the workflow only builds. Deploying is on: the site is live at `https://p8x.cottageworker.com` (a
CNAME record at the domain's DNS host, Gandi, and the custom domain in Settings -> Pages), the address `site_url` in
`mkdocs-publish.yml` names.
