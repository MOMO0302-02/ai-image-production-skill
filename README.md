<h1 align="center">🖼️ ai-image-production-skill</h1>

<p align="center">
  Provider-agnostic AI &amp; hybrid <strong>static e-commerce product image</strong> production system for coding agents.
</p>

<p align="center">
  <strong>English</strong> · <a href="README_CN.md">简体中文</a>
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-v0.3.4--beta-orange" />
  <img alt="Stage" src="https://img.shields.io/badge/stage-Beta-yellow" />
  <img alt="Evals" src="https://img.shields.io/badge/evals-6%20scenarios%20%7C%2030%20%2B%2016%20triggers-brightgreen" />
  <img alt="SKILL.md" src="https://img.shields.io/badge/SKILL.md-45%20lines-informational" />
  <img alt="Tests" src="https://img.shields.io/badge/tests-116%2F116%20strict-success" />
</p>

---

A standalone, provider-agnostic skill repository dedicated to **pure static e-commerce product image suites** — white-background main photos, scene hero images, static PDP detail galleries, social image-only carousels, promo posters/banners, and multi-SKU batch color consistency (PNG / JPG / WebP, `sRGB`). The sole distributable package lives cleanly under [skill/ai-image-production/](skill/ai-image-production/) and installs across Claude Code, Antigravity, Codex, Cursor, OpenCode, and Magpie.

> **Public Beta (`v0.x-beta`)**: Currently in public Beta prior to `v1.0.0`. Full release notes live in [CHANGELOG.md](CHANGELOG.md).

## Three-Way Boundary: Static Images vs Video vs Private Ops

| Deliverable | Owner Skill |
| :--- | :--- |
| White-bg main photos, scene heroes, static PDP galleries, image-only carousels, promo posters (PNG/JPG/WebP) | **`ai-image-production`** |
| Videos, video keyframes (`K01..Kn`), video covers/thumbnails, silent dynamic PDP MP4 | [`ai-video-production`](https://github.com/MOMO0302-02/ai-video-production-skill) |
| Private ops portals, mascot avatars, ad-spend attachments, internal warehouses | Your private ops skill |

Shared visual-fidelity rules (anti-white-label washing, 5 banned AI fake-light stems, `2x` logo text check, global compliance tables, and `image.*` capability routing) are **referenced by skill name and exact section title** from `ai-video-production` — never duplicated.

## Core Capabilities (v0.3.4-beta)

- **Blind-Slimmed Docs (`-35.5%`), Real Product Source-Link Gate & Clean Scripts (v0.3.4-beta)**: Trimmed core Markdown (`35,085 B -> 22,647 B`, `SKILL.md` `45L / 2,752C`) while preserving full pre-prod benchmark & comment pain-point workflows; added explicit real in-stock physical product & verifiable e-commerce source-link requirement (banning AI-fabricated products); removed `2` non-exempt inline comments from `scripts/image_qa_kit.py` (`docs/ADR_SCRIPTS.md`, **116/116** strict tests passing).

- **Hardened Validator & Upgraded `image_qa_kit.py` Engine (v0.3.2-beta)**: Extended `validate_skill.py` leak scanning to `evals/`; upgraded `image_qa_kit.py` with Playwright Chromium binary detection, multi-SKU star-anchor & `Decimal` bundle-price checks, pure-Python ICC sRGB parser, format-aware white-bg tolerance, connected-component occupancy (blocking 2-dot bypass), social aspect-ratio & Taobao `750/790px` slice checks, carousel-aware `scaffold --force`, and `plan --verify-delivery` 1:1 manifest reconciliation (**116/116** strict tests passing).

- **Dual-Model Word-by-Word Audit (v0.3.1-beta)**: 22 consensus edits across 10 files (`Gemini 4 Neon` × `codex/gpt-6.3-astra`, **both `PASS` / 0 blockers**): Amazon main-image rule clarified to zero *added marketing text* while preserving native print (`2x` check), `Colorways` single-variable recolor exception added, `cold_sku_swap_candidate` unified to dual-platform lack of demand, `image_qa_kit.py` surgical fixes applied (fail-closed 24B PNG, safe prompt stems, full `375px` mobile preview), and `Playwright/Chromium` detection boundary noted.

- **Conversion Gallery & Composition Craft** ([composition-and-typography.md](skill/ai-image-production/references/composition-and-typography.md)): Main-image CTR vs secondary-image CVR 6–7 slide buyer decision sequence, Amazon `>=85%` tight crop & zero-text compliance, `~375px` mobile squint readability, 4-tier route selection, and the **Pixel-Lock Layered Pipeline** (`BiRefNet/Bria RMBG → FLUX Fill/Kontext scene-only prompt → IC-Light relighting → low-denoise 0.20–0.35 composite + tile upscale`).
- **8 Image Model Families Playbook** ([image-models-guide.md](skill/ai-image-production/references/image-models-guide.md)): Practical usage, prompt syntax, key parameters, and pitfalls for **Nano Banana 3**, **GPT Image (1.5/2.6)** (zero external real faces), **Seedream (4.5/5.0/5.5)** (PNG-only transparency, no `4K`/`1:1` in prompt), **FLUX (Kontext/Fill/2/3 Klein)** (gateway `enhance_prompt` caveat), **Midjourney v7** (single-value `--ow`), **Ideogram**, **Recraft** (SVG icons), **Qwen Image Edit**, and local **ComfyUI** — with zero hardcoded static prices.
- **6 High-Difficulty Static Verticals & Compliance** ([verticals-and-realism.md](skill/ai-image-production/references/verticals-and-realism.md)): Apparel chirality & half-width vs full-circumference math, Food `3800K–4500K` appetizing daylight exception, Beauty neutral `5200K–5600K` swatch fidelity, Large Appliances `24–26mm` anti-miniature scale anchors, Collectibles/Blind Boxes `2x` box-print fidelity, POD `Mockup / Preview` disclosure (never on Amazon main images), anti-hallucination physics checks, piece-count conservation, and bundle price/trademark hygiene.
- **Platform Specs, 7D Static Localization & Funnel Repair** ([ecom-platform-specs.md](skill/ai-image-production/references/ecom-platform-specs.md) · [localization-and-benchmark.md](skill/ai-image-production/references/localization-and-benchmark.md)): Exact specs for Amazon, Taobao/Tmall, Xiaohongshu `3:4`, Instagram `4:5`, TikTok photo carousels `9:16`, Shopee/Lazada/Shopify; pre-gen benchmark & review-objection mining; 7D localization (incl. UK/AU/NZ RHD, single-unit/single-currency, DE/FR/ES expansion, Arabic RTL `<bdi>` Fail-Closed, Thai `line_height >= 1.35`, zero flag emojis); Wave 1–3 static repair funnel (broken `IMG01` re-anchored from `product_refs`); and CTR/CVR single-variable A/B testing.
- **Executable Zero-Dep Static QA Toolkit** ([scripts/image_qa_kit.py](skill/ai-image-production/scripts/image_qa_kit.py) · [qa-and-delivery.md](skill/ai-image-production/references/qa-and-delivery.md)): `env | plan | probe | scaffold` CLI with optional Pillow/NumPy pixel checks (`CMYK_FORBIDDEN`, `RESOLUTION_TOO_LOW`, strict Amazon `1:1` & `>=85%`, `WHITE_BG_IMPURE` incl. low-alpha gray borders, `SUBJECT_CLIPPED`, near-white subject occupancy checks, `SIBLING_DIMENSION_MISMATCH`, `claim_evidence` validation, safe `6px` contact grid & `375px` mobile preview, plus Fail-Closed shaping detection).

## Repository Layout

```text
ai-image-production-skill/
├── skill/ai-image-production/           # Sole distributable package (9 files)
│   ├── SKILL.md                         # 45-line lean orchestrator & routing boundary
│   ├── references/                      # 6 on-demand domain playbooks
│   ├── scripts/image_qa_kit.py          # env | plan | probe | scaffold CLI
│   └── assets/templates/                # image_suite.template.json (schema 1.1)
├── evals/
│   ├── evals.json                       # 6 static-image scenarios (30 assertions)
│   └── trigger_suite.json               # 16-case sanitized 3-way routing suite
├── tools/                               # Zero-dep validator, strict tests, release builder
├── .github/workflows/release.yml        # Automated Beta/GA GitHub Release workflow
├── CHANGELOG.md                         # Bilingual English + 简体中文 release notes
└── README.md / README_CN.md
```

## Quick Verification & Build

```powershell
python -B -X utf8 tools/validate_skill.py
python -B -X utf8 tools/test_skill.py --strict
python -B -X utf8 tools/build_release.py --version 0.3.4-beta
```

Verified on `v0.3.4-beta`: `validate_skill.py` **0 errors**, `test_skill.py --strict` **`116/116` passed (0 skipped)**, deterministic build package **`37,699 B`**.
