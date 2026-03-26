# GitHub + what teammates need

## What this repo includes

- `scripts/`, `requirements.txt`, `README_PIPELINE.md`, `PROCESS_LOG.md`, `FINDINGS.md`, and (unless you change `.gitignore`) the **CSV outputs** under `data/processed/` (~tens of MB).

## What is *not* in GitHub (by design)

| Item | Why | How teammates get it |
|------|-----|----------------------|
| `dva.sqlite` | ~157 MB; GitHub blocks files **> 100 MB** | Shared folder (OneDrive), USB, or **Git LFS** if you set it up |
| `ZIP Shape Files/` | ~hundreds of MB | [Census TIGER/Line 2020 ZCTA5](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html) |
| `*.geojson`, `*.gpkg` | Were multi-GB | Not required; map in QGIS from `zip_quadrant_for_map.csv` + shapefile |

Teammates run `python scripts/run_all_pipeline.py` once they place `dva.sqlite` in the **project root** and add the shapefile under `ZIP Shape Files/` (see `README_PIPELINE.md`).

---

## One-time setup (your machine)

1. **Create an empty repo on GitHub** (github.com → New repository).  
   - Name e.g. `dva-zip-transit`.  
   - Do **not** add README/license if you will push an existing folder (avoids merge noise).  
   - Note the repo URL, e.g. `https://github.com/YOUR_ORG/dva-zip-transit.git`

2. **In Terminal**, from the project folder:

```bash
cd "/path/to/project"
git init
git branch -M main
git add .
git status   # confirm no huge files listed
git commit -m "Initial commit: pipeline scripts and processed CSVs"
git remote add origin https://github.com/YOUR_ORG/dva-zip-transit.git
git push -u origin main
```

3. **Invite collaborators:** GitHub repo → **Settings** → **Collaborators** (or team access for an org repo).

## Authentication

GitHub no longer accepts account passwords for `git push`. Use **SSH keys** or **HTTPS + Personal Access Token** (fine-grained or classic with `repo` scope). [GitHub docs: authenticating](https://docs.github.com/en/get-started/git-basics/about-remote-repositories).

## If you must put `dva.sqlite` in Git

Use **[Git Large File Storage (LFS)](https://git-lfs.com/)** *before* the first commit that adds the file, or keep sharing the DB outside Git (simplest for class projects).
