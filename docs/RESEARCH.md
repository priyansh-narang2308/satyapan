# Research Report — Patram Innovision Hackathon

Compiled 21 Dec 2026. Every statement below is tagged with its source. **[verified]** = read directly
from the source during this session. **[pending]** = could not be inspected yet (blocked) and must be
confirmed before we rely on it.

---

## 1. Executive Intelligence Report

### 1.1 Event facts [verified: bharatgen.hackerearth.com, HackerEarth event page]

| Item | Fact |
|---|---|
| Dates | 18 Dec 2026 – 28 Dec 2026. The HackerEarth page shows **8:00 PM – 11:59 PM IST**: we read this as starting 18 Dec 20:00 and **closing 28 Dec 23:59 IST**. Our own deadline is **28 Dec 18:00 IST**, which gives us a 6-hour buffer. |
| Team size | 1–4. About 174 registrations and 165 teams as of 21 Dec. |
| Submission | Every track: a video of up to 3 minutes and a write-up of up to 2 pages covering the problem, approach, results, failures and next steps. Tracks 2–4 also need a public repository and evaluation evidence. Track 1 needs a workflow JSON, at least 15 test cases with outcomes written beforehand, and a results table. |
| Prizes | **The two sources disagree.** The microsite says ₹2 lakh in total: ₹1 lakh for the grand winner, plus 5 × ₹10k for "most innovative" and 5 × ₹10k for "most well executed". HackerEarth says ₹6 lakh in total: ₹1 lakh first prize, ₹50k most innovative, ₹50k most well executed. The grand prize is ₹1 lakh in both. |
| Rubric | Evaluation quality 25, Results 25, Use of Patram 20, Problem and impact 15, Demo and documentation 15. |

### 1.2 How judging actually works [verified]

1. Organisers first check completeness, the rules, and whether the submission runs.
2. **They re-run the evaluation**, or the workflow test cases for Track 1. *"Results that do not reproduce receive no Results points."* That puts 25 points at stake on reproducibility alone.
3. **Judges then test on documents of their own**, beyond the team's data. The system must degrade gracefully on unseen document types and must never silently fail.
4. What judges look for on "Use of Patram": *"Goes beyond basic OCR: OCR 3.0 prompts, element parsing, abstention. Bonus for clever ways around the model's limits."* The T&C repeat the bonus: *"Clever ways to work around Patram's limits earn bonus points."*
5. What judges look for on "Evaluation quality": *"Relevant public benchmarks covered, gaps filled with a well-built test set, fair baselines, an honest look at failures."*
6. What judges look for on "Results": *"Clear gains over the baseline that hold up when organisers re-run them and judges test them."*

### 1.3 Hard rules [verified]
- Patram must do the document reading. Other open models may assist.
- Data must be synthetic, public, or explicitly permitted. **Never** use real Aadhaar, PAN, bank or medical records.
- Check every benchmark's licence, and never train on benchmark test data.
- Fine-tuning is allowed (the weights are Apache 2.0).
- Track 1 only: the process must be outside the Playground's 18 templates. The microsite gives 1,000 credits; HackerEarth says organisers may raise this to 10,000.

### 1.4 Track-specific "what wins" lines [verified]
- T1: *"Catch the problems a careful clerk would catch, rarely flag clean cases, and test hard, realistic examples."*
- T2: *"A clear finding, backed by numbers."*
- T3: *"Most answers accepted, very few wrong ones among them, and the trade-off between the two shown clearly."*
- T4: *"A real, specific problem solved, proven with numbers, at a cost users could pay."* User feedback adds weight.

### 1.5 Competitive read
- The field is broad: 165 teams, many of them single-person, and the event is explicitly beginner-friendly. Most teams will build T1 Playground flows or a T2 RAG over PDFs, which is the path of least resistance.
- Few teams will produce a **statistically controlled** evaluation with held-out templates, degradation sweeps and reproducible cached runs. That gap is our opportunity. Half the rubric (Evaluation and Results) rewards exactly this.

---

## 2. Patram 1.5 Technical Deep Dive

### 2.1 Repository facts [verified via HF API, revision `02bef1fe7f87ee19288aacca852a7314567e3d96`, last modified 2026-11-26]
- The repository is **gated** with auto-approval ("Access is granted straight away") after a form that asks for name, organisation, country, role and intended use. **Our HF account `priyansh2308` is not yet approved.** README.md is readable, but every other file returns HTTP 403. **Blocker:** the user must submit the access form.
- Files present: `configuration_patram15.py`, `modeling_patram15.py`, `processing_patram15.py`, `image_processing_patram15.py`, `video_processing_patram15.py`, `vision_ops_patram15.py`, `chat_template.jinja`, `examples/{hf_examples.py, inference_hf.py, vllm_examples.py}`, `examples/assets/{budget-*.png, electricity-bill.png, lab-report.png, ncert-contents.png, uidai-form.png, lecture.mp4}`, `vllm_patch/{launch_vllm.sh, register_arch.py, patram15_vllm0.30.0_patched.py, chat_template_trained.jinja}`.
- The presence of `video_processing_patram15.py` and `lecture.mp4` shows the processor also accepts **video** input. This is not advertised in the capability table.
- Weight shards: 5.35 GB + 5.36 GB + 4.81 GB = **15.52 GB** in BF16. With activations and KV cache, the full model needs about 18–20 GB, which matches the organisers' "20 GB+ GPU".

### 2.2 Architecture [verified: model card technical-details table]
| Property | Value |
|---|---|
| Vision encoder | google/siglip2-so400m-patch14-384 |
| Language decoder | allenai/Olmo-3-7B-Instruct |
| Parameters | 7.8B |
| Context | 32,768 tokens |
| Languages | English and code-mixed pages |
| Licence | Apache 2.0 |
| Inference | Transformers 4.57.6 + torch 2.10.0 with `trust_remote_code=True`, **greedy decoding (`do_sample=False`)**, or vLLM 0.30.0 with the shipped patch (Docker, served model name `patram`, OpenAI-compatible `/v1`). |

[pending] The connector type, image tiling, max resolution, visual tokens per page, chat-template roles and multi-image syntax. These are in the gated code. We will verify them the moment access is granted, and record them in `docs/EXPERIMENTS.md`.

### 2.3 Capabilities [verified: model card, Playground landing page, HackerEarth "Know the model"]
| Capability | Notes relevant to us |
|---|---|
| Doc parsing | Plain text, Markdown, HTML or JSON. Handles handwriting, scene text and code-mixed text. |
| Element parsing | Tables (nested and complex), charts, formulas and diagrams. |
| Ask anything | Multi-image and multi-step questions. |
| Key-value extraction | JSON with a user schema, or "as printed". Units are normalised. |
| **OCR 3.0** | Prompt-controlled region (by position *or meaning*), format, details (text, structure, style, layout, **image quality**), label names, and exclusions or masking. Example from the Playground: *"Only the billing history, as JSON. Mask the consumer's details."* The blog says blurred or smudged text "is flagged as it is read". |
| **Abstention** | Example from the Playground: model output *"I don't know: the amount is blurred. Best guess ₹28,450, which the subtotal confirms."* So the abstention format is **`I don't know:` + reason + optional best guess + optional evidence**. The blog also claims "a confidence for each value" and that "a blank field stays blank". [pending: whether the per-value confidence is emitted by the open weights, and in what format.] |

Benchmarks [verified: blog via fetch]: overall 83, PatramBench 85 among models of its size, OCR 3.0 task 96, abstention task 87 (first of 21 models). PatramBench is English, with 15 tasks and 11,828 items; the full release is "coming soon", so we **cannot** use it.

### 2.4 Technical opportunities that follow from these facts
1. **The abstention best guess is a free second opinion.** When Patram says "I don't know … best guess X", deterministic checks (arithmetic, checksums, words versus figures) can *recover* X with evidence instead of discarding it. This is a direct "clever way around the model's limits".
2. **OCR 3.0 gives independent, targeted re-reads**: "Only the supplier GSTIN, exactly as printed, character by character", or "Only the amount in words". Different prompts and regions yield partially independent errors, so agreement between them is a strong correctness signal.
3. **Image-quality reporting through OCR 3.0** can be combined with classical blur and skew metrics.
4. **Greedy decoding plus token logprobs** (Transformers `output_scores`, or vLLM `logprobs`) may give a token-level signal. **Unverified**; logprobs are a predictor, not a calibrated probability.

### 2.5 Deployment feasibility [verified locally]
| Option | Status | Verdict |
|---|---|---|
| Local Mac M4, 16 GB unified memory, 44 GB free disk | 15.5 GB of BF16 weights do not fit alongside the OS. bitsandbytes does not run on MPS. Custom architecture, so no llama.cpp/MLX conversion exists. | **Not viable** for the model. Use the Mac for the app, the data generator and evaluation. |
| **Modal** (account `priyansh-narang2308` authenticated; CLI works) | L4 or A10G (24 GB) runs BF16 (Transformers server in `serving/modal_app.py`; vLLM patch optional). The Starter plan normally includes $30/month of free credit, about 35–40 L4-hours. | **Primary.** Transformers server behind an OpenAI-style route (decision 21 Dec; see AUDIT.md). |
| Kaggle (`kaggle.json` present) | 2 × T4 at 16 GB each, about 30 h/week free. Model splits across both GPUs with FP16 (T4 has no BF16). | **Fallback.** Batch evaluation only; no live demo. |
| HF Jobs | Account is not Pro and `canPay=False`. | Not available. |
| Playground | Needs sign-in and agreement that uploads train BharatGen models. 5 credits per model step. | Only for Track 1, or as a manual sanity check. |

---

## 3. Public resources [verified licences via HF API]
| Dataset | Licence | Use |
|---|---|---|
| CORD v2 (naver-clova-ix/cord-v2) | CC-BY-4.0 | Public receipt key-value extraction: menu, subtotal and total. Selective-extraction benchmark. |
| DUDE (jordyvl/DUDE_loader) | CC-BY-4.0 | DocVQA with **unanswerable** questions. Public abstention benchmark. |
| DocVQA (validation split) | RRC research terms | Generic single-page QA, ANLS. Validation split only; test answers are hidden. |
| FUNSD, SROIE | No licence on HF mirror; originals are research-only | Not needed. Excluded to avoid licence doubt. |
| ChartQA | GPL-3.0 | Out of scope for the chosen track. |

## 4. Related work (general knowledge, not inspected this session)
Selective classification (Geifman & El-Yaniv 2017), risk-coverage and AURC metrics, conformal risk control and Learn-then-Test (Angelopoulos et al.), and self-consistency as a confidence signal (Wang et al.). Industrial IDP products (for example AWS Textract and Azure Document Intelligence) expose per-field confidence but **do not** provide statistically guaranteed error rates or domain-validator fusion. Open-source parsers (Docling, Marker, docTR, Tesseract) provide no abstention at all.
