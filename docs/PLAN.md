# 7c. Locked Execution Plan (deadline: our cut-off 28 Dec 18:00 IST, official 23:59 IST)

| Day | Deliverables | Exit criterion |
|---|---|---|
| **21 Dec** | Research + decision docs ✅; repo; GST validators + tests; synthetic generator v1; Modal vLLM server code | Validators pass the tests; 20 sample invoices render |
| **22 Dec** | Patram access → pin revision, inspect code/template; Modal endpoint live; run hf/vLLM examples; probe abstention, OCR 3.0 and logprob behaviour on 30 dev docs; record in EXPERIMENTS.md | Patram reads a synthetic invoice end to end via the client |
| **23 Dec** | Generate all splits + manifests (hashes); R0–R3 read channels; parser; cache; feature builder | `dev` run complete, cached |
| **24 Dec** | Decision layer (LR + CP threshold); baselines B0–B3; evaluation runner + plots; FastAPI + UI v1 | Full pipeline on `dev` with a risk–coverage plot |
| **25 Dec** | Calib fit → freeze; run test_seen / test_heldout / stress; CORD + DUDE runs | All metrics JSON + figures committed |
| **26 Dec** | Failure analysis; ablations; fix only high-impact bugs (re-freeze on calib, log it); UI polish (evidence view) | FAILURE_ANALYSIS.md written |
| **27 Dec** | Clean-clone reproduction; README; 2-page write-up; video storyboard + recording | Fresh-clone `run_evaluation.sh` reproduces the numbers |
| **28 Dec** | Submit by 18:00 IST; verify links | Submission confirmed |

Compute budget: about 1,350 synthetic docs + 100 CORD + 300 DUDE questions. Each doc gets about 2.5 Patram calls with the cascade, so about 4,000 calls. At an estimated 1–2 s per call on an L4 with batching, that is about 2–3 GPU-hours, inside Modal's free credit.
