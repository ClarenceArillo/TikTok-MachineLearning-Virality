# Verification Record

Verified on 16 November 2026 for model run `7430e783df12`.

## Completed checks

| Check | Observed result |
| --- | --- |
| Real source audit | 1,000,000 records, 55 columns, 998,590 distinct posts; all 55 fields documented |
| Training | Four models fit/compared; random forest selected using validation only |
| Point-in-time boundaries | Training observations before May posts; validation observations before June test posts |
| Final evaluation | 33,237 test posts; AP 0.11519, prevalence 0.08653, ROC-AUC 0.57331 |
| Unit/API suite | 16 tests passed |
| Notebook execution | All six notebooks, 25 code cells, zero execution errors |
| Notebook hierarchy | Every code cell has a preceding title/description and following markdown interpretation |
| Python and JavaScript syntax | `compileall` and `node --check web/app.js` passed |
| Dependencies | `pip check` passed; fresh-install dependency resolution passed |
| Artifact manifest | SHA256 and run ID verified against the local trained bundle |
| Local HTTP service | Readiness, metadata prediction, and observed benchmark returned successful real-model responses |
| Linux Docker build | Image `tiktok-reach-lab` built successfully with pinned runtime dependencies |
| Container startup | Non-root `appuser`, read-only root filesystem, temporary /tmp, readiness healthy |
| Container contents | Source dataset excluded |
| Container HTTP checks | UI/assets, readiness, example prediction, and observed benchmark succeeded |

The prediction example returned the same probability (approximately 0.07935) from the native Python service and Linux container. The artifact SHA256 is `03e47d15b97e213f586cd19d640eda8d5bf08a3eec186a82bd0625920182cc4a`; the source dataset hash is recorded in `outputs/run/report.json`.

## Verification limits

The browser access host was unavailable, so desktop/mobile visual rendering and real browser interaction were not inspected. JavaScript syntax and the actual HTTP/API delivery path were checked. The application has not been published to an external host or tested under production load.

The software checks do not establish strong predictive accuracy. The measured discrimination is modest, and historical calibration does not validate new-market or 2026 performance.

## Repeat the checks

```powershell
python -m unittest discover -s tests -v
python scripts/execute_notebooks.py --in-place
python scripts/verify_project.py
node --check web/app.js
powershell -File scripts/verify_container.ps1
```

The container verification script builds the image, starts a temporary loopback-only service on port 18080, checks API examples against the saved run, and removes its own test container. Current machine-readable notebook/artifact/API verification is saved at `outputs/run/verification.json`. Retraining produces a new run ID and requires a new verification record.
