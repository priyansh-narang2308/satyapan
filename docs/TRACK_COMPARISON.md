# Four-Track Analysis, Twelve Concepts, and Ranking

## 3. Four-track competitive analysis

| | T1 Paperwork on autopilot | T2 Read, then retrieve | T3 Zero silent errors | T4 Built for Bharat |
|---|---|---|---|---|
| Build surface | No-code Playground | Open weights + code | Open weights + code | Open weights + code |
| Evaluation required | ≥15 workflow cases; no public benchmarks | Public benchmarks + compare against ≥1 other reader | Public benchmarks + own stress set; accuracy among accepted answers vs review share | Public benchmarks + ≥30 target documents, per-field accuracy, ppm, latency, ₹/1k pages, quantisation impact |
| Ceiling on "Use of Patram" | Limited to Playground blocks | Parsing + QA | **Abstention + OCR 3.0 + element parsing are the core mechanism** | Reading + whatever the product needs |
| Expected crowding | High (beginner path) | High (RAG is the default idea) | Medium | Medium |
| Compute need | None (credits) | Moderate (index many pages) | Moderate (several reads per doc, cascaded) | High (several quantised variants × throughput runs) |
| Unique risk | Credits; Playground ToS; no-code ceiling; workflow re-run by organisers on *their* account | Hard to beat strong baselines clearly; "a clear finding" is vague | Must prove error control on **unseen** docs; synthetic-data criticism | User feedback expected; cost claims need repeated GPU runs; quantised custom architecture may not load |

## 4. Twelve product concepts

Scores: J = judge appeal, F = 7-day feasibility, D = technical differentiation (each 1–5).

### Track 1
| # | Concept | User and pain | Documents | Checks | J/F/D |
|---|---|---|---|---|---|
| 1a | **Scholarship desk verifier** (state post-matric scholarship) | College scholarship nodal officers verifying documents for thousands of applicants | Income certificate, caste certificate, marksheet, fee receipt | Income ≤ ceiling, name match across documents, marksheet year, fee receipt vs institute | 4/4/2 |
| 1b | **GeM / PSU vendor-bid document screener** | Procurement clerks screening bid packets | Udyam certificate, CA turnover certificate, experience certificates, EMD exemption | Turnover ≥ threshold over 3 years, experience value, Udyam category vs EMD exemption | 4/3/3 |
| 1c | **RTE 25% admission verifier** | School/BEO staff | Birth certificate, residence proof, income certificate | Age window, distance/ward, income cap | 3/4/2 |

Shared weakness: the Playground limits what technical contribution is visible, and the organisers re-run the workflow, so variance in credits and access is a risk.

### Track 2
| # | Concept | User and pain | Differentiation | J/F/D |
|---|---|---|---|---|
| 2a | **Circular-aware policy QA**: RBI/state circulars, with supersession tracking and page citations | Bank compliance staff | Retrieval that knows "circular X amends Y"; answer from the latest version | 4/3/3 |
| 2b | **Element-level table/chart retrieval** over annual reports and budgets | Analysts | Index tables and charts as separate parsed elements (HTML/JSON) vs page-markdown baseline | 3/4/3 |
| 2c | **Hindi questions over English scans** (Param 2 Embedding) | Citizens and RTI applicants | Cross-lingual retrieval with not-found detection | 4/3/3 |

Shared weakness: crowded. Beating the baseline clearly and convincingly is hard in 7 days.

### Track 3
| # | Concept | User and pain | Differentiation | J/F/D |
|---|---|---|---|---|
| **3a** | **Satyapan: risk-controlled GST invoice extraction for input-tax-credit (ITC) books** | MSME accountants and CA firms keying purchase invoices. One wrong GSTIN or tax amount means an ITC mismatch against GSTR-2B and a GST notice. | GST invoices carry **built-in redundancy**: GSTIN check digit, state code vs place of supply, CGST = SGST, qty × rate, column sums, **amount in words vs figures**. These are fused with Patram's abstention, OCR 3.0 targeted re-reads and logprobs into a **calibrated decision with a statistically bounded accepted-error rate** | 5/4/5 |
| 3b | **Trustworthy DocQA**: accept/review/abstain on any page and question | Any back office | Generic signals (self-abstention, prompt agreement, crop re-read) evaluated on DUDE unanswerables + DocVQA | 4/4/3 |
| 3c | **Lab-report value extraction** with unit and reference-range plausibility | Diagnostics data entry | Physiological plausibility + unit checks | 3/3/3 (medical data must be synthetic; judges may dislike) |

### Track 4
| # | Concept | User and pain | Differentiation | J/F/D |
|---|---|---|---|---|
| 4a | **Kirana bill → ledger**: handwritten shop bills into GST-ready accounts | Small shopkeepers | Handwriting + cost per 1,000 bills on L4 with quantisation | 4/3/3 |
| 4b | **Court order → actions and deadlines** | Litigants and legal-aid clinics | Long multi-page orders; deadline extraction | 4/2/3 (long docs vs 32k context, legal accuracy risk) |
| 4c | **Marksheet digitisation for scholarship desks** | Board/university archives | Throughput-optimised batch pipeline | 3/3/2 |

## 5. Winning-opportunity ranking

### 5.1 Rubric-weighted track scores (expected attainable points, our honest estimate)
| Criterion (weight) | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| Evaluation quality (25) | 16 | 20 | **23** | 19 |
| Results (25) | 15 | 17 | **21** | 17 |
| Use of Patram (20) | 13 | 15 | **18** | 14 |
| Problem and impact (15) | 12 | 10 | 12 | **14** |
| Demo and docs (15) | 11 | 12 | **13** | 12 |
| **Total** | 67 | 74 | **87** | 76 |

Reasoning per cell:
- T3 Evaluation is highest because the track's own metric (selective risk vs coverage) is a precise, well-established statistic. A generator gives exact ground truth, and template hold-out tests generalisation honestly.
- T3 Use of Patram is highest because abstention and OCR 3.0 are *the mechanism*, not a garnish. Those are the two features the rubric names.
- T4 Impact is highest because user feedback and cost speak directly to impact, but its Results depend on measurements that are expensive to repeat.
- T1 is capped by the no-code surface and by credits.

### 5.2 Secondary factors (1–5)
| Factor | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| Safe test-document availability | 3 | 4 | **5** (fully synthetic with exact GT + CC-BY public sets) | 3 |
| Baseline availability | 2 | 4 | **5** (raw Patram, self-abstention only, logprob-only) | 3 |
| Readiness for judges' own documents | 3 | 3 | **4** (generic layer + domain layer) | 3 |
| Compute feasibility | 5 | 3 | 4 | 2 |
| 7-day execution risk (5 = low) | 4 | 3 | 4 | 2 |
| Demo quality | 3 | 4 | **5** (traffic-light states + evidence on a real invoice are instantly legible) | 4 |

### 5.3 Top three concepts overall
1. **3a Satyapan (T3)**: 87. Rich deterministic redundancy, so we can measurably beat raw Patram at the same coverage. Clear Indian user.
2. **4a Kirana bill → ledger (T4)**: 76. Strong impact, but the speed, cost and quantisation evidence is expensive and fragile.
3. **2c Hindi over English (T2)**: 74. Good story; its gains depend on an embedding model outside our control.

Best per track: T1 → 1b, T2 → 2c, T3 → 3a, T4 → 4a.
