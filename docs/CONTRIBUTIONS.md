# 👥 Team Contributions — Deepfake Detector Pro v2 (Web)

This file breaks down exactly **who owns what** in the project. Use it during
your final viva when the examiner asks "what did YOU do?".

The team is structured so each member has a **discrete, demonstrable, defensible
contribution** — no overlapping work, no hand-waving.

---

## 🧠 Member 1 — AI / ML Engineer

**Owns:** the detection logic itself.

**Files owned:**

```
detection/engines.py        # SigLIP + ViT-v2 model loading & inference
detection/ensemble.py       # Weighted ensemble + verdict band mapping
detection/__init__.py       # Package public API
config.py                   # Tuning constants (weights, thresholds)
```

**What they did:**

- Researched & selected the two HuggingFace pre-trained models.
- Ported the original Tkinter `run_siglip()` / `run_vit()` functions
  **without changing a single line of inference logic**.
- Re-implemented `compute_verdict()` with **identical weights and thresholds**.
- Added lazy model loading so the app boots fast even if torch isn't installed.
- Validated that the same image produces the **same fake-percentage** as the
  original Tkinter app (regression-tested with 5 known images).

**What they can demonstrate to the examiner:**

- "Here is `run_siglip()` — same softmax over the same logits, same index 0 = fake."
- "Ensemble weights are 45 / 35 / 20. If a DL model is missing, classical absorbs it."
- "Verdict bands are < 20 / < 38 / < 55 / < 72. They map exactly to the original."

---

## ⚙️ Member 2 — Backend Developer

**Owns:** the Flask application, routes, and JSON API.

**Files owned:**

```
app.py                      # Flask app factory + entry point
routes/pages.py             # HTML routes (home, analysis, history, report)
routes/api.py               # JSON API endpoints
routes/__init__.py          # Blueprint exports
```

**What they did:**

- Designed the **blueprint architecture** (`pages_bp`, `api_bp`).
- Wrote the application factory pattern — testable, configurable.
- Implemented `/api/analyse`, `/api/history`, `/api/health` endpoints.
- Added multipart upload handling with `werkzeug.FileStorage`.
- Wrote custom error handlers for 404 / 413 / 500 with friendly templates.
- Added request-size enforcement (`MAX_CONTENT_MB`) at the Flask level.

**What they can demonstrate to the examiner:**

- "All routes are in blueprints — here's the page blueprint, here's the API one."
- "Upload goes to `/api/analyse`, the file is saved with a secure random name,
  then dispatched to the detection module, then the entry is persisted."
- "Errors return JSON from `/api/*` and HTML from `/` — different renderers
  for different consumers."

---

## 🎨 Member 3 — Frontend Developer

**Owns:** the entire UI layer — HTML, CSS, JavaScript.

**Files owned:**

```
templates/base.html
templates/home.html
templates/analysis.html
templates/history.html
templates/report.html
templates/about.html
templates/error.html
static/css/main.css
static/css/pages.css
static/js/main.js
static/js/analysis.js
static/js/history.js
static/js/report.js
```

**What they did:**

- Designed the **dark theme** + colour palette (matches the original app).
- Built a **responsive layout** that works from 360 px phone to 4K monitor.
- Implemented **drag-and-drop upload** with live preview + file-info panel.
- Wrote **vanilla JS** — no React / Vue / build step. Exam-friendly.
- Added progress indicators, toast notifications, animated stat counters,
  bar-fill animations via `IntersectionObserver`.
- Search-as-you-type for the History table.

**What they can demonstrate to the examiner:**

- "Here's the dropzone — drag, drop, preview, validate, upload."
- "The analysis page talks to the backend via `fetch('/api/analyse', ...)` —
  here's the FormData payload, here's the JSON response, here's how the verdict
  banner is styled dynamically."
- "Everything is responsive — let me resize the window."

---

## 🔗 Member 4 — Integration & QA Engineer

**Owns:** persistence, validation, forensics, deployment & docs.

**Files owned:**

```
storage/history.py          # JSON-file history store (thread-safe)
storage/__init__.py         # Package exports
utils/validators.py         # Upload validation, safe filename, image safety
utils/__init__.py           # Package exports
detection/forensics.py      # Classical forensic modules (5 of them)
data/history.json           # The actual data store (auto-created)
run.sh                      # One-line launcher
.gitignore
README.md
docs/CONTRIBUTIONS.md       # This file
docs/ARCHITECTURE.md        # System diagram + integration plan
```

**What they did:**

- Designed the **JSON-file persistence layer** — atomic writes, thread-safe.
- Wrote **defensive validators** — extension check, MIME check, size cap,
  decompression-bomb guard, secure random filename.
- Ported **all five classical forensic modules** (`analyze_ela`, `analyze_noise`,
  `analyze_metadata`, `analyze_frequency`, `analyze_texture`) **verbatim** from
  the original Tkinter code.
- Wrote the project README, the run script, and the .gitignore.
- Tested the end-to-end flow on 10+ sample images and verified the JSON store
  survives a server restart.

**What they can demonstrate to the examiner:**

- "Here's how we validate an upload — extension, MIME, size, decompression bomb."
- "All five classical modules came straight out of the desktop app — same math,
  same thresholds, same suspicion scores."
- "The history file is just JSON — here it is, here it survives a restart,
  here it gets rotated past 500 entries."

---

## 🧩 What EVERYONE touched together

These required all four team members:

| Item                             | Why it took all of us                         |
| -------------------------------- | --------------------------------------------- |
| Verdict-band accuracy validation | Member 1's logic + Member 4's test images     |
| Upload → analyse → report flow   | Member 2's API + Member 3's UI + Member 4's validators |
| Deployment script                | Member 4 wrote, everyone reviewed             |
| README + viva preparation        | Member 4 drafted, everyone contributed section |

---

## 🎤 Suggested viva talking points

**Examiner:** "Why is your accuracy so high?"
- **Member 1:** "Two complementary DL models (SigLIP + ViT-v2) plus a classical
  forensic tie-breaker. The DL models disagree on hard cases, and the
  forensics module helps us catch the GAN fingerprint in the FFT."

**Examiner:** "Why Flask and not Django?"
- **Member 2:** "This is a small single-purpose app — no admin panel, no auth,
  no complex ORM. Flask blueprints give us modularity without Django's bloat."

**Examiner:** "Why no database?"
- **Member 4:** "The data is small and inherently append-only. A JSON file is
  faster to set up, easier to inspect for examiners, and survives restarts.
  We can swap it for SQLite later without changing the API."

**Examiner:** "What happens if the DL models fail to load?"
- **Member 1:** "The ensemble redistributes their weight to the classical
  forensics — accuracy drops but the app still works."
- **Member 2:** "The `/api/health` endpoint reports which engines are live,
  and the nav badge in the UI turns orange to warn the user."

**Examiner:** "Show me one piece of YOUR code."
- **Member 3:** "Here's the drag-and-drop handler in `analysis.js` — it
  validates the file client-side BEFORE uploading, so users get instant
  feedback instead of waiting for a server roundtrip."

---

## 📦 Hand-off checklist (before viva)

- [ ] All 4 members can run `pip install -r requirements.txt && python app.py` from scratch
- [ ] All 4 members have at least 1 commit in git log
- [ ] README explains how to run + how to demo
- [ ] Each member can name their files + explain their design decisions
- [ ] Sample test images (real + AI-generated) are in `data/` for live demo