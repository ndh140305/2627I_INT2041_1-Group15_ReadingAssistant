# Demo documents (auto-provisioned)

Five PDFs every account receives on first login / opening the library. They exist so a
demo never starts with an empty library, and so the app can be shown immediately
without waiting for ingestion.

| File | Title | Layout | Difficulty on our model |
|---|---|---|---|
| `test-1.pdf` | Solar System — Simple English Wikipedia | single column, images | easy-leaning: 24 easy / 10 medium / 14 hard (mean 0.43) |
| `test-2.pdf` | Photosynthesis — Wikipedia | single column, diagram | hard-leaning: 16 / 18 / 28 (mean 0.56) |
| `test-3.pdf` | Attention Is All You Need (NeurIPS 2017) | single column, equations | mixed: 22 / 3 / 13 (mean 0.44) |
| `test-4.pdf` | Deep Residual Learning (CVPR 2016) | **two columns**, figures/tables | mixed: 6 / 16 / 8 (mean 0.54) |
| `test-5.pdf` | BERT (NAACL 2019) | **two columns**, tables | easy-leaning: 54 / 11 / 23 (mean 0.34) |

Counts are prose paragraphs easy / medium / hard. Measured after the seed bundle was rebuilt
on 2026-12-15 with the **v3** difficulty artifact (deberta+lr trained on human labels,
`labels_TV2.csv`; see `data/calibration/difficulty_v1.json`) and the extractor with
heading/figure-text fixes. Every document has prose paragraphs at all three levels, so
the colour legend, the popup and the quiz can all be demonstrated on any of them.

The v3 model was trained on 140 arXiv paragraphs only (no easy corpus yet, D-26), and
its held-out macro-F1 is 0.44, below the 0.65 target. Levels on these demo documents
are therefore rough: for example a third of the Simple English Wikipedia paragraphs come
out as hard.

## No overlap with the training corpus

Training data so far: **arXiv 2611.\*** papers (`data/raw/`, labelled in `data/labels/`);
earlier artifacts also used **PLOS ONE** papers and **OneStopEnglish**. The
five documents above come from Simple English Wikipedia, English Wikipedia, NeurIPS
2017 proceedings, CVF open access (CVPR 2016) and ACL Anthology (NAACL 2019) — none of
them appears in `data/raw/`, `data/labels/` or the OneStopEnglish export.

## Sources and licences

| File | Source | Licence |
|---|---|---|
| `test-1.pdf` | https://simple.wikipedia.org/wiki/Solar_System | CC BY-SA 4.0 |
| `test-2.pdf` | https://en.wikipedia.org/wiki/Photosynthesis | CC BY-SA 4.0 |
| `test-3.pdf` | https://proceedings.neurips.cc/paper_files/paper/2017/hash/3f5ee243547dee91fbd053c1c4a845aa-Abstract.html | CC BY 4.0 |
| `test-4.pdf` | https://openaccess.thecvf.com/content_cvpr_2016/html/He_Deep_Residual_Learning_CVPR_2016_paper.html | IEEE/CVF open access |
| `test-5.pdf` | https://aclanthology.org/N19-1423/ | CC BY 4.0 |

The PDFs are redistributed here only for coursework demonstration. Licences are also
stored per document (`documents.license`) and shown by the API.

## How it works

- `bundle.json` holds extraction + difficulty output for all five files, produced once
  by `backend/scripts/build_seed_bundle.py`. It is why a new account gets the documents
  in ~1 second instead of re-running PyMuPDF + DeBERTa.
- `app/services/seed.py` inserts one `documents` row per user (private, `status=ready`,
  `source='seed:<key>'`), one ready `ingest_jobs` row, plus the paragraphs and sentences.
  It is idempotent and keyed by `source`, so deleting one in the UI and logging in again
  recreates only that document.
- Triggered from `POST /api/auth/login` and `GET /api/documents`.
- The shared PDFs are never deleted when a user deletes their copy.
- Disable with `SEED_ENABLED=false`; point somewhere else with `SEED_DIR=...`.

## Rebuilding

```bash
cd backend
python scripts/build_seed_bundle.py     # needs torch + HF weights for deberta+lr
```

Re-run it after changing extraction/segmentation or the difficulty artifact so the
stored paragraphs stay consistent with runtime behaviour.
