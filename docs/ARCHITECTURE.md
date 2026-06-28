# 🏗️ Architecture

## Request flow (single image analysis)

```
┌──────────┐  POST /api/analyse  ┌──────────────────────────────────────┐
│ Browser  │ ──────────────────► │ Flask app                            │
│ Analysis │   (multipart)       │  ├─ routes/api.py  (validates)       │
│ page     │                     │  ├─ utils/validators (sanity checks) │
└────┬─────┘                     │  ├─ detection/ensemble.py (engines)  │
     │                           │  │    ├─ SigLIP (45 %)               │
     │                           │  │    ├─ ViT-v2  (35 %)               │
     │                           │  │    └─ forensics (20 %)             │
     │                           │  │        ├─ ELA                      │
     │                           │  │        ├─ Noise                    │
     │                           │  │        ├─ Metadata                 │
     │                           │  │        ├─ FFT                      │
     │                           │  │        └─ Texture                  │
     │                           │  ├─ storage/history.py (persist)     │
     │                           │  └─ data/history.json                │
     │                           └─────────────────┬────────────────────┘
     │                                             │
     │  JSON entry {id, verdict, fake_pct, ...}    │
     │  ◄──────────────────────────────────────────┘
     │
     ├─► Renders result banner on Analysis page
     │
     └─► "View Full Report" link → /report/<id>
            │
            ├─► routes/pages.py fetches entry from storage
            └─► templates/report.html renders full breakdown
```

## Page → route → API map

| Page              | Route              | Calls                                                |
| ----------------- | ------------------ | ---------------------------------------------------- |
| Home              | `GET /`            | `GET /api/health` (for engine status)                |
| Analysis          | `GET /analysis`    | (none)                                               |
| Analysis → submit | —                  | `POST /api/analyse` (multipart upload)               |
| History           | `GET /history`     | (server-rendered, no client fetch needed)            |
| History → search  | —                  | (client-side filter only)                            |
| History → clear   | —                  | `DELETE /api/history`                                |
| Report            | `GET /report/<id>` | (server-rendered, no client fetch needed)            |
| About             | `GET /about`       | (none)                                               |

## Storage layout (data/history.json)

```json
{
  "version": 1,
  "entries": [
    {
      "id": "a3f9e2b1c4d8",
      "timestamp": "2026-06-27T11:12:34Z",
      "filename": "suspect_photo.jpg",
      "stored_filename": "9c1a3b8e2f47.jpg",
      "file_type": "jpg",
      "file_size_kb": 482.3,
      "processing_time_sec": 2.41,
      "verdict": "🔴 Deepfake / AI-Generated",
      "confidence": "High",
      "fake_pct": 87.4,
      "category_scores": {
        "real": 5,
        "deepfake": 60,
        "aigen": 32,
        "edited": 3
      },
      "siglip_fake": 0.912,
      "vit_fake": 0.886,
      "classical_score": 73.5,
      "findings": [
        "9 periodic FFT peaks — GAN artifact",
        "Very low noise — AI or heavy processing",
        "Texture too consistent across scales"
      ],
      "classical": {
        "ela":       { "suspicion": 0.6,  "findings": [...], "error_level": 2.1 },
        "noise":     { "suspicion": 0.65, "findings": [...], "noise_level": 0.8 },
        "metadata":  { "suspicion": 0.25, "findings": [...], "has_exif": false },
        "frequency": { "suspicion": 0.85, "findings": [...], "hf_energy": 0.04 },
        "texture":   { "suspicion": 0.5,  "findings": [...], "tex_variation": 3.2 }
      },
      "engines_available": { "siglip": true, "vit": true },
      "image_url": "/api/history/image/9c1a3b8e2f47.jpg"
    }
  ]
}
```

## Why a JSON file (not SQLite)?

- **Zero setup** — no DB engine, no migrations, no migrations folder.
- **Human-inspectable** — examiner can `cat data/history.json | jq`.
- **Single-file backup** — `cp data/history.json backup.json` and you're done.
- **Atomic writes** — `os.replace()` after writing to `.tmp` survives crashes.
- **Thread-safe** — `threading.Lock()` around all reads/writes.

The `HistoryStore` class is the only thing that touches the file — swap
it for SQLite later without touching any other code.