# 🕵️ Deepfake Detector Pro v2 — Web Edition

A production-ready Flask web application that detects deepfakes and AI-generated
images using a **three-engine ensemble** (SigLIP + ViT-v2 + classical forensics).

Built as a **final-year project** by a team of 4. The original detection logic
was migrated verbatim from a Tkinter desktop app — **the math is identical**.

---

## ✨ Features

- 📤 **Drag-and-drop image upload** (JPG, PNG, BMP, WEBP)
- 🧠 **3-engine ensemble:** SigLIP (94.4 %) + ViT-v2 (92.1 %) + classical forensics (20 %)
- 📊 **Detailed report page** — per-engine scores, category breakdown, forensic findings
- 📋 **History log** — every analysis persisted to a JSON file
- 🎨 **Modern dark UI** — vanilla HTML/CSS/JS, no build step
- 🔒 **Defensive uploads** — extension + MIME + size + decompression-bomb guards
- 🧵 **Thread-safe storage** — atomic JSON writes with file locking
- 📦 **No external DB** — JSON file as storage, easy to back up

---

## 📁 Project Structure

```
deepfake-detector-web/
├── app.py                       # Flask entry point + app factory
├── config.py                    # Centralised configuration
├── requirements.txt
│
├── detection/                   # ML / forensics — extracted from original
│   ├── __init__.py
│   ├── engines.py               # SigLIP + ViT model loading & inference
│   ├── forensics.py             # ELA, noise, FFT, texture, metadata
│   └── ensemble.py              # Weighted ensemble + verdict bands
│
├── storage/                     # Persistence layer
│   ├── __init__.py
│   └── history.py               # JSON-file history store (thread-safe)
│
├── routes/                      # Flask blueprints
│   ├── __init__.py
│   ├── pages.py                 # HTML routes
│   └── api.py                   # JSON API
│
├── utils/                       # Helpers
│   ├── __init__.py
│   └── validators.py            # Upload validation, safe filename, etc.
│
├── templates/                   # Jinja2 templates
│   ├── base.html
│   ├── home.html
│   ├── analysis.html
│   ├── history.html
│   ├── report.html
│   ├── about.html
│   └── error.html
│
├── static/                      # Frontend assets
│   ├── css/
│   │   ├── main.css
│   │   └── pages.css
│   ├── js/
│   │   ├── main.js              # Shared helpers + nav status
│   │   ├── analysis.js          # Upload + analyse flow
│   │   ├── history.js           # Search + clear
│   │   └── report.js            # Bar animation
│   └── uploads/                 # User-uploaded images (gitignored)
│
├── data/
│   └── history.json             # History log (auto-created)
│
├── docs/
│   ├── CONTRIBUTIONS.md         # Per-team-member breakdown
│   └── ARCHITECTURE.md          # System architecture diagram
│
├── run.sh                       # One-line launcher
└── .gitignore
```

---

## 🚀 Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

> First run will download the SigLIP (~372 MB) and ViT-v2 (~330 MB) model weights
> from HuggingFace. Subsequent runs use the local cache.

### 2. (Optional) Verify models loaded

```bash
python check_models.py
```

This will tell you whether both DL engines are active or if you need to fix something.

### 3. Launch

```bash
python app.py
```

or with the helper script:

```bash
./run.sh
```

### 4. Open

```
http://127.0.0.1:5000
```

---

## 🧠 Manual model download (offline / slow internet)

If automatic download keeps failing, you can pre-download the model files manually
and drop them into `./models/`:

### SigLIP — [`prithivMLmods/deepfake-detector-model-v1`](https://huggingface.co/prithivMLmods/deepfake-detector-model-v1)

Download these files and place in `models/siglip/`:

| File | Download |
| --- | --- |
| config.json | https://huggingface.co/prithivMLmods/deepfake-detector-model-v1/resolve/main/config.json |
| model.safetensors | https://huggingface.co/prithivMLmods/deepfake-detector-model-v1/resolve/main/model.safetensors |
| preprocessor_config.json | https://huggingface.co/prithivMLmods/deepfake-detector-model-v1/resolve/main/preprocessor_config.json |

### ViT-v2 — [`prithivMLmods/Deep-Fake-Detector-v2-Model`](https://huggingface.co/prithivMLmods/Deep-Fake-Detector-v2-Model)

Download these files and place in `models/vit/`:

| File | Download |
| --- | --- |
| config.json | https://huggingface.co/prithivMLmods/Deep-Fake-Detector-v2-Model/resolve/main/config.json |
| model.safetensors | https://huggingface.co/prithivMLmods/Deep-Fake-Detector-v2-Model/resolve/main/model.safetensors |
| preprocessor_config.json | https://huggingface.co/prithivMLmods/Deep-Fake-Detector-v2-Model/resolve/main/preprocessor_config.json |

Then run `python check_models.py` to confirm both engines load from disk.

---

## 🧪 Verifying it works

| Page          | URL              | Purpose                              |
| ------------- | ---------------- | ------------------------------------ |
| Home          | `/`              | Landing + engine status + stats      |
| Analysis      | `/analysis`      | Upload + run detection               |
| History       | `/history`       | All past analyses (newest first)     |
| Report        | `/report/<id>`   | Detailed per-analysis breakdown      |
| About         | `/about`         | Team credits + tech stack            |

### JSON API

| Method | Endpoint                  | Purpose                                |
| ------ | ------------------------- | -------------------------------------- |
| GET    | `/api/health`             | Engine status + uptime                 |
| POST   | `/api/analyse`            | Upload image + run full pipeline       |
| GET    | `/api/history`            | List all entries (newest first)        |
| GET    | `/api/history/<id>`       | Single entry detail                    |
| DELETE | `/api/history`            | Wipe all history                       |
| GET    | `/api/history/image/...`  | Serve an uploaded image                |

Example curl:

```bash
curl -F "image=@photo.jpg" http://127.0.0.1:5000/api/analyse | jq
```

---

## ⚙️ Configuration

All tunables live in `config.py`:

| Key                   | Default               | Notes                                  |
| --------------------- | --------------------- | -------------------------------------- |
| `MAX_CONTENT_MB`      | 25                    | Upload size cap                        |
| `ALLOWED_EXTS`        | jpg/jpeg/png/bmp/webp  | Whitelisted extensions                 |
| `MAX_IMAGE_PIXELS`    | 8_000_000             | Decompression-bomb guard               |
| `WEIGHT_SIGLIP`       | 0.45                  | Do NOT change without re-validating    |
| `WEIGHT_VIT`          | 0.35                  | Do NOT change without re-validating    |
| `WEIGHT_CLASSICAL`    | 0.20                  | Do NOT change without re-validating    |
| `THRESHOLD_*`         | 20/38/55/72           | Verdict band cutoffs                   |
| `HISTORY_MAX_ENTRIES` | 500                   | Soft cap — oldest pruned past this     |

Environment variables:

- `FLASK_SECRET` — change in production
- `FLASK_DEBUG=1` — enable debug mode
- `HOST`, `PORT` — bind address
- `EAGER_LOAD_MODELS=1` — load DL engines at startup (slower boot)

---

## 🧠 Detection pipeline (unchanged)

The three-engine ensemble is **bit-for-bit identical** to the original Tkinter
script. The only difference is the input source (file path string instead of a
Tk variable) and a serialisable output dict.

```
                ┌──────────────┐
                │ Input image  │
                └──────┬───────┘
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
   ┌────────┐    ┌─────────┐    ┌──────────────┐
   │ SigLIP │    │ ViT-v2  │    │  Classical   │
   │ 45 %   │    │  35 %   │    │  Forensics   │
   └────┬───┘    └────┬────┘    │     20 %     │
        │             │         └──────┬───────┘
        │ fake_prob   │ fake_prob     │ suspicion
        └────────┬────┴────────┬──────┘
                 │             │
                 ▼             ▼
            ┌──────────────────────┐
            │ Weighted ensemble    │
            │ fake_pct ∈ [0, 100]  │
            └──────────┬───────────┘
                       ▼
            ┌──────────────────────┐
            │ Verdict band mapping │
            │  Real / Uncertain /  │
            │  Fake / Deepfake     │
            └──────────────────────┘
```

---

## 👥 Team contributions

See `docs/CONTRIBUTIONS.md` for the per-member breakdown.

---

## 📜 License

Final-year project — internal use only. Models are © their respective authors
on HuggingFace and used under their published licenses.