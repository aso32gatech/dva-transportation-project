# Share the project: GitHub + large files

Use **two channels**: (1) **GitHub** for code, docs, and processed CSVs; (2) **cloud/USB** (or Git LFS / Releases) for anything **too big** or **blocked** by GitHub.

---

## What goes where

| Location | What | Purpose |
|----------|------|---------|
| **GitHub** | `scripts/`, `requirements.txt`, `README_PIPELINE.md`, `PROCESS_LOG.md`, `FINDINGS.md`, `data/processed/*.csv`, Census CSV folders, `.gitignore` | Teammates clone this to get runnable code and your tabular outputs. |
| **Not in Git** (see `.gitignore`) | `dva.sqlite` (~157 MB), `ZIP Shape Files/` (~hundreds of MB), `*.geojson`, `*.gpkg` | Too large or over GitHub’s **100 MB per-file** limit; share separately (below). |

Teammates who only need **numbers/maps from CSVs** can stop after `git clone`. To **rerun the full pipeline**, they must add `dva.sqlite` to the project root and the ZCTA shapefile under `ZIP Shape Files/` (see `README_PIPELINE.md`).

---

## Part A — Put the repo on GitHub (commands)

### A0. Prerequisites

- [Git](https://git-scm.com/downloads) installed (`git --version` in Terminal).
- A [GitHub](https://github.com) account.
- For `git push`: **SSH key** *or* **HTTPS + Personal Access Token** (GitHub no longer accepts account passwords). [Connecting to GitHub](https://docs.github.com/en/authentication).

### A1. Create the empty repo on the website

1. Log in → **+** → **New repository**.
2. Choose a name (e.g. `dva-zip-project`).
3. Leave **empty** (no README, no .gitignore from the template) if you already have commits locally—avoids a merge mess.
4. Copy the URL GitHub shows, e.g. `https://github.com/YOUR_USERNAME/dva-zip-project.git`

### A2. If Git is **not** initialized yet (first time only)

```bash
cd "/path/to/your/project"
git init
git branch -M main
git add .
git status    # verify dva.sqlite and ZIP Shape Files do NOT appear
git commit -m "Initial commit: pipeline and outputs"
```

*(This repo may already have `git init` and a first commit—if so, skip `git init` and skip commit if there’s nothing new.)*

### A3. Connect GitHub and push

```bash
cd "/path/to/your/project"

# Only if you have not added origin yet:
git remote add origin https://github.com/YOUR_USERNAME/dva-zip-project.git

# If origin already exists but is wrong:
# git remote remove origin
# git remote add origin https://github.com/YOUR_USERNAME/dva-zip-project.git

git push -u origin main
```

If Git asks you to log in over HTTPS, use a **Personal Access Token** as the password. If you use SSH, the remote should look like `git@github.com:YOUR_USERNAME/dva-zip-project.git` instead.

### A4. Invite classmates

On GitHub: **Repository → Settings → Collaborators → Add people** (or your org’s team permissions).

### A5. When you change files later

```bash
cd "/path/to/your/project"
git add -A                    # or: git add path/to/specific/file
git status
git commit -m "Describe the change"
git push
```

### A6. Push rejected / remote already exists

- **`remote origin already exists`:** use `git remote -v` to check. To replace: `git remote remove origin` then `git remote add origin <url>` again.
- **`failed to push ... non-fast-forward`:** someone else pushed first—run `git pull --rebase origin main` then `git push`.
- **`File ... is 100.00 MB` / `GH001`:** a file exceeds GitHub’s limit—remove it from the commit, add it to `.gitignore`, and share it via Part B instead.

---

## Part B — Share the large files (pick one approach)

### Option 1 — OneDrive / Google Drive / Dropbox (simplest for class teams)

**You do:**

1. Create a folder only your team can access, e.g. `DVA_project_large_files`.
2. Upload:
   - `dva.sqlite` (from the **project root**), and/or
   - The whole **`ZIP Shape Files`** folder (zip it first if the site prefers one file):

   ```bash
   cd "/path/to/your/project"
   zip -r ZCTA2020_shapefile.zip "ZIP Shape Files"
   ```

3. Share the folder or link with teammates (view/edit as appropriate).

**Teammates do:**

1. `git clone` the GitHub repo and `cd` into it.
2. Download `dva.sqlite` into that folder (same level as `scripts/`).
3. Unzip `ZCTA2020_shapefile.zip` so the shapefile path matches the README, e.g.  
   `ZIP Shape Files/tl_2020_us_zcta520.shp`  
   (create `ZIP Shape Files` if needed and put the `.shp`, `.shx`, `.dbf`, `.prj`, etc. inside).

---

### Option 2 — GitHub Release (one big zip, not in Git history)

Good for a **snapshot** teammates download occasionally.

1. On your machine, build a zip **without** the `.git` folder:

   ```bash
   cd "/path/to/your/project"
   zip -r ~/Desktop/dva_large_assets.zip dva.sqlite "ZIP Shape Files"
   ```

2. On GitHub: **Releases → Create a new release → attach** `dva_large_assets.zip` as a **binary asset**.
3. Teammates download the zip from the Release page and unpack into their cloned repo.

*Note: GitHub may warn on very large release assets; if upload fails, use Option 1.*

---

### Option 3 — Git LFS (stores large files on GitHub’s LFS servers)

Use if you want **`dva.sqlite` inside the repo** but not as a normal blob. **Install** [Git LFS](https://git-lfs.com/) first (`git lfs install`).

**Important:** LFS must be set up **before** you `git add` the large file the first time (or you need to migrate history—avoid that for a class project).

```bash
cd "/path/to/your/project"
git lfs install
git lfs track "*.sqlite"
# Remove dva.sqlite from .gitignore temporarily (delete the line `dva.sqlite`) so Git can track it
git add .gitattributes dva.sqlite
git commit -m "Add dva.sqlite via Git LFS"
git push
```

Free LFS quota is limited; **784 MB of shapefiles** may be painful—often people LFS only the DB and still share shapefiles via OneDrive or Census download.

---

### Option 4 — USB / shared lab drive

Copy `dva.sqlite` and the `ZIP Shape Files` folder to the drive. Same placement rules as Option 1 for teammates.

---

## Quick checklist for you

- [ ] Push code + CSVs to GitHub (`git push`).
- [ ] Add collaborators on GitHub.
- [ ] Upload **`dva.sqlite`** + **ZCTA shapefiles** via OneDrive/Drive **or** Release zip **or** LFS (DB only).
- [ ] Message teammates: “Clone the repo, then copy these two into the same folder as `scripts/` …” and link to this file or `README_PIPELINE.md`.

---

## Teammates — minimal clone + run (after they have large files)

```bash
git clone https://github.com/YOUR_USERNAME/dva-zip-project.git
cd dva-zip-project
# place dva.sqlite here; place shapefile under ZIP Shape Files/
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/run_all_pipeline.py
```
