# Changelog

All notable changes to `ai-image-production-skill` are documented in this file.

> **Public Beta (`v0.x-beta`)**: All releases prior to `1.0.0` use the `v0.x-beta` Beta series (`1.0.0` is reserved for GA).

## [0.3.4-beta] - 2026-12-24
### English
- **Empirical Blind-Benchmarked Slimming (`-35.5%` core Markdown)**: Trimmed Class 1/2 code-restating prose across `SKILL.md` and `references/` (`35,085 B -> 22,647 B`, `SKILL.md` `45L / 2,752C`) while preserving full pre-prod benchmark & comment pain-point workflows.
- **Real Product Source-Link Requirement**: Added explicit requirement in [verticals-and-realism.md](skill/ai-image-production/references/verticals-and-realism.md) for real in-stock physical products with verifiable original e-commerce links (banning AI-fabricated or unlinked products).
- **Comment Pruning**: Removed `2` non-exempt inline comments from `scripts/image_qa_kit.py` (`2 -> 0`, `-2` lines, AST-identical) and extracted design decision to [docs/ADR_SCRIPTS.md](docs/ADR_SCRIPTS.md).
- **Verification**: `tools/validate_skill.py` `0 errors`, `tools/test_skill.py --strict` **116/116 passed (0 failed, 0 skipped)**.

### 简体中文
- **盲测实证瘦身（核心 Markdown `-35.5%`）**：移除 `SKILL.md` 与 `references/` 中复述代码的赘述（`35,085 B → 22,647 B`，`SKILL.md` `45L / 2,752C`），完整保留产前高热对标与评论痛点反哺流程。
- **真品与原始电商链接硬门禁**：在 [verticals-and-realism.md](skill/ai-image-production/references/verticals-and-realism.md) 明确商品必须为真实在售实物且具可核实的原始电商链接，严禁 AI 虚构无货源商品。
- **脚本注释清理**：清理 `scripts/image_qa_kit.py` 中 `2` 条非豁免注释（`2 → 0`，`-2` 行，AST 完全一致），关键决策迁至 [docs/ADR_SCRIPTS.md](docs/ADR_SCRIPTS.md)。
- **验证结果**：`tools/validate_skill.py` **`0 errors`**，`tools/test_skill.py --strict` **`116/116` 全过（0 失败 / 0 跳过）**。

## [0.3.3-beta] - 2026-12-22
### English
- **Wording Clarifications**:
  - Clarified the Amazon main-image reference in [verticals-and-realism.md](skill/ai-image-production/references/verticals-and-realism.md) as zero added marketing text while preserving authentic native product printing with `2x` verification.
  - Clarified `cold_sku_swap_candidate=true` phrasing in [localization-and-benchmark.md](skill/ai-image-production/references/localization-and-benchmark.md) to explicitly state pausing production and recommending SKU replacement.
- **Verification**: With local gitignored `.local-blocklist.txt` active — `tools/validate_skill.py` `0 errors`, `tools/test_skill.py --strict` **116/116 passed (0 failed, 0 skipped)**.

### 简体中文
- **措辞精确化微调**：
  - 完善 [verticals-and-realism.md](skill/ai-image-production/references/verticals-and-realism.md) 中 Amazon 主图规则简称，明确为“零后加营销文字、保留真品原生印字并 `2×` 验字”。
  - 完善 [localization-and-benchmark.md](skill/ai-image-production/references/localization-and-benchmark.md) 中 `cold_sku_swap_candidate=true` 表述为“暂停硬拍并建议换品”。
- **验证结果**：在启用本地 `.local-blocklist.txt`（已被 `.gitignore` 忽略）条件下，`tools/validate_skill.py` **`0 errors`**，`tools/test_skill.py --strict` **`116/116` 全过（0 失败 / 0 跳过）**。

## [0.3.2-beta] - 2026-12-22
### English
- **Validator Leak Scan (`CODE-09`)**: Extended [tools/validate_skill.py](tools/validate_skill.py) secret, host-path, and `.local-blocklist.txt` scanning to include `evals/` alongside `skill/ai-image-production/`.
- **`scripts/image_qa_kit.py` QA Engine Upgrade (`CODE-10`)** ([qa-and-delivery.md](skill/ai-image-production/references/qa-and-delivery.md)):
  - Added zero-subprocess Playwright Chromium binary detection in `env` (`PLAYWRIGHT_BROWSERS_PATH` + OS caches).
  - Added multi-SKU-safe star-anchor validation (`anchor_approval`, `per_sku_anchors`, anti cross-SKU chaining) and optional `Decimal` minor-unit bundle-price arithmetic verification (`0` decimals for `JPY/KRW/VND/IDR`, `2` otherwise).
  - Added pure-Python ICC sRGB parser (`NON_SRGB_ICC_PROFILE` error / `MISSING_ICC_PROFILE` warning), format-aware white-bg tolerance (strict `255` on lossless PNG/VP8L vs JPEG-90 tolerance), pure-NumPy 8-connected-component occupancy (blocking 2-dot bbox bypass), social aspect-ratio enforcement (`tiktok_carousel` `9:16`, `xiaohongshu` `3:4`, `ig_carousel` `4:5`/`1:1`), and variable-height Taobao `750/790px` slices (`200–1500px`).
  - Made `scaffold` carousel-aware with `--force` overwrite guard, and added `verify_delivery()` / `plan --verify-delivery <dir>` 1:1 manifest-to-deliverables reconciliation.
- **Regression Tests**: Grew `tools/test_skill.py --strict` from `62` to **116/116 passed (0 failed, 0 skipped)**; `validate_skill.py` `0 errors / 0 warnings`.

### 简体中文
- **校验器脱敏扩展（`CODE-09`）**：[tools/validate_skill.py](tools/validate_skill.py) 将密钥、宿主路径与 `.local-blocklist.txt` 扫描扩展至 `evals/` 目录。
- **`scripts/image_qa_kit.py` 质检引擎升级（`CODE-10`）**（[qa-and-delivery.md](skill/ai-image-production/references/qa-and-delivery.md)）：
  - `env` 新增零子进程 Playwright Chromium 真实二进制检测（`PLAYWRIGHT_BROWSERS_PATH` 与默认缓存）。
  - `plan` 新增多 SKU 星型锚定校验（`anchor_approval`、`per_sku_anchors`、拦跨 SKU 串联）与可选 `Decimal` 最小货币单位组合价算术校验（`JPY/KRW/VND/IDR` 0 位，其余 2 位）。
  - `probe` 新增纯 Python ICC sRGB 解析（非 sRGB 报错、缺 ICC 仅告警）、格式区分纯白底容差（无损 PNG/VP8L 严控 `255`，有损保留 JPEG-90 容差）、8 连通域主体占比（拦截双角黑点绕过）、社媒画幅强检（`tiktok_carousel` `9:16` / `xiaohongshu` `3:4` / `ig_carousel` `4:5` 或 `1:1`）及淘宝 `750/790px` 变高模块切片（`200–1500px`）。
  - `scaffold` 支持轮播平台骨架与 `--force` 防覆盖；新增 `verify_delivery()` / `plan --verify-delivery <dir>` 清单-交付文件 1:1 对账。
- **回归验证**：`tools/test_skill.py --strict` 由 `62` 扩充至 **`116/116` 全过（0 失败 / 0 跳过）**；`validate_skill.py` `0 errors / 0 warnings`。

## [0.3.1-beta] - 2026-12-22
### English
- **Dual-Model Word-by-Word Audit (22 Consensus Edits Across 10 Files)**: Audited all 9 distributable files plus `evals/trigger_suite.json` via two independent models (`Gemini 4 Neon` × `codex/gpt-6.3-astra`) across 2 adversarial review rounds; `SKILL.md` kept lean at **`48` lines / `3,189` chars** (`<=80L / 4,000C`), zero private leaks, both models final verdict **`PASS` (0 blockers)**.
- **Amazon Print Preservation, Colorways Exception & Unified Cold-SKU Rule** ([ecom-platform-specs.md](skill/ai-image-production/references/ecom-platform-specs.md) · [image-models-guide.md](skill/ai-image-production/references/image-models-guide.md) · [localization-and-benchmark.md](skill/ai-image-production/references/localization-and-benchmark.md) · [composition-and-typography.md](skill/ai-image-production/references/composition-and-typography.md) · [evals/trigger_suite.json](evals/trigger_suite.json)):
  - Clarified Amazon main image rule as zero **added marketing text**, badges, watermarks, or unrelated props while preserving authentic native product printing with `2x` verification (aligned with `trigger_suite.json` I04 wording).
  - Added single-variable recolor (`Colorways`) exception to preserve-all-attributes guidance: only the target region changes to the specified color name and `#HEX`, keeping print, silhouette, and camera angle locked.
  - Unified `cold_sku_swap_candidate=true` to trigger only when both target and fallback reference platforms lack qualified demand evidence (missing differentiation evidence alone triggers extra research, not SKU swap).
- **`scripts/image_qa_kit.py` Surgical Fixes & Tooling Clarity** ([image_qa_kit.py](skill/ai-image-production/scripts/image_qa_kit.py) · [qa-and-delivery.md](skill/ai-image-production/references/qa-and-delivery.md)): Fail-closed on 24-byte header-only PNGs, hardened banned prompt stems, removed silent `paths[:6]` mobile-preview truncation, and clarified `Playwright/Chromium` module-vs-binary detection note; `validate_skill.py` `0 errors`, `test_skill.py --strict` **62/62 passed**.

### 简体中文
- **双模型逐字对抗审计精修（10 文件 / 22 条共识改写）**：经 `Gemini 4 Neon` × `codex/gpt-6.3-astra` 两轮独立盲审、对抗互挑与 Diff 复审，`SKILL.md` 保持精简（**48 行 / 3,189 字符** <= `80L / 4,000C`），零私域词泄露，双模型终审全部 **`PASS`（0 blocker）**。
- **Amazon 主图原生印字保留、`Colorways` 换色例外与冷品判定统一**（[ecom-platform-specs.md](skill/ai-image-production/references/ecom-platform-specs.md) · [image-models-guide.md](skill/ai-image-production/references/image-models-guide.md) · [localization-and-benchmark.md](skill/ai-image-production/references/localization-and-benchmark.md) · [composition-and-typography.md](skill/ai-image-production/references/composition-and-typography.md) · [evals/trigger_suite.json](evals/trigger_suite.json)）：
  - 明确 Amazon 主图为**零后加营销文字**、零徽章、零水印、零无关道具，同时完整保留真品原生印字并执行 `2×` 验字（同步更新 `trigger_suite.json` I04 表述）。
  - 为多轮编辑保底锁句补齐 `Colorways` 单变量换色例外：仅允许指定区域按目标色名与 `#HEX` 改色，其余区域、原生印字、轮廓与机位保持不变。
  - 统一 `cold_sku_swap_candidate=true` 仅在目标平台与备用参考端均无有效需求证据时触发（仅缺差异化证据时补查，不直接换品）；简化跨文档 `§二` 指针。
- **`scripts/image_qa_kit.py` 外科修复与检测边界透明化**（[image_qa_kit.py](skill/ai-image-production/scripts/image_qa_kit.py) · [qa-and-delivery.md](skill/ai-image-production/references/qa-and-delivery.md)）：对 24 字节纯头部 PNG fail-closed、加固禁用提示词词根、移除 `375px` 预览静默 `paths[:6]` 截断，并注明 `Playwright/Chromium` 模块检测不保证浏览器可执行文件存在；`validate_skill.py` `0 errors`，`test_skill.py --strict` **`62/62` 全过**。

## [0.3.0-beta] - 2026-12-21
### English
- **Expanded Evaluation & Sanitized 3-Way Trigger Suite**: Upgraded [evals/evals.json](evals/evals.json) from 3 to **6 scenarios (30 substantive assertions)** covering global localization/RTL Fail-Closed, layered pixel-lock + 8-model routing, vertical traps, and QA probe/funnel repair; expanded [evals/trigger_suite.json](evals/trigger_suite.json) from 12 to **16 tough 3-way boundary cases** (`private-ops` sanitized enum, **16/16 = 100%** blind accuracy, **0%** false-trigger rate).
- **Hardened `scripts/image_qa_kit.py`**: Fixed same-dir `--grid`/`--mobile-preview` self-consumption and arbitrary input-file overwrite guard (`OUTPUT_OVERWRITES_INPUT`); added stdlib WebP header fallback (`VP8X`/`VP8L`/`VP8 `) and corrupt-image batch isolation; blocked low-alpha semi-transparent gray borders (`RGBA(230,230,230,32)`, `RGBA(120,120,120,6)`) from bypassing `WHITE_BG_IMPURE`; enforced near-white (`<254`) low-contrast warning + occupancy check; enforced strict Amazon `1:1` (`w == h`) and `>=85%` occupancy floor; promoted `SIBLING_DIMENSION_MISMATCH` to batch error; and tightened `FACTUAL_CLAIM_RE` (`99%`, `500ml` with CJK adjacency) for mandatory `claim_evidence`.
- **Cross-Repo SSOT Validator, Strict Tests & Model Guide Polish**: Fixed [tools/validate_skill.py](tools/validate_skill.py) cross-repo script loading; grew [tools/test_skill.py](tools/test_skill.py) `--strict` to **62/62 passing assertions (0 skipped)**; refined [image-models-guide.md](skill/ai-image-production/references/image-models-guide.md) (`FLUX 3 Klein` gateway `enhance_prompt` caveat & Midjourney single-value `--ow`).
- **Bilingual Showcase Docs & Automated Release CI**: Added full English/Chinese `README.md` / `README_CN.md`, bilingual `CHANGELOG.md`, and `.github/workflows/release.yml` (deterministic `.zip` + `.skill` prerelease assets).

### 简体中文
- **评测集扩充与 16 题脱敏路由测试集**：[evals/evals.json](evals/evals.json) 扩至 **6 大场景（30 条断言）**（覆盖全球本地化/RTL Fail-Closed、分层像素锁与 8 大模型选型、垂类陷阱、自动探针与漏斗返修）；[evals/trigger_suite.json](evals/trigger_suite.json) 扩至 **16 题三向边界测试**（全部脱敏为通用 `private-ops` 枚举，盲测 **`16/16 = 100%`**、误触率 **`0%`**）。
- **`scripts/image_qa_kit.py` 边界全面硬化**：修复同目录预览自吞与任意原图覆盖保护（`OUTPUT_OVERWRITES_INPUT`）；补齐 WebP 头部解析降级与坏图不中断整批；彻底拦截低透明度/半透明灰底绕过 `WHITE_BG_IMPURE`；近白商品（`<254`）同时触发低对比度警告与占比越界错误；Amazon 主图改为严格 `w == h` 正方形与 `>=85%` 硬底线；`SIBLING_DIMENSION_MISMATCH` 升级为批级错误；加固 `FACTUAL_CLAIM_RE` 拦截无 `claim_evidence` 的 `99%`/`容量500ml`。
- **校验器、严测与模型手册精修**：修复 [tools/validate_skill.py](tools/validate_skill.py) 跨仓加载脚本逻辑；[tools/test_skill.py](tools/test_skill.py) `--strict` 扩充至 **`62/62` 全过（0 跳过）**；完善 [image-models-guide.md](skill/ai-image-production/references/image-models-guide.md) 中 `FLUX 3 Klein` 网关开关差异与 Midjourney 单值 `--ow` 说明。
- **双语门面与自动发版**：补齐中英文 `README.md` / `README_CN.md`、双语 `CHANGELOG.md` 及 `.github/workflows/release.yml` 自动打包发布工作流。

## [0.2.0-beta] - 2026-12-21
### English
- Added [verticals-and-realism.md](skill/ai-image-production/references/verticals-and-realism.md) (6 static verticals, anti-hallucination physics, claim-evidence/trademark/pricing hygiene), [localization-and-benchmark.md](skill/ai-image-production/references/localization-and-benchmark.md) (pre-gen benchmark, 7D static localization incl. NZ RHD, Wave 1–3 repair, CTR/CVR funnel diagnostics & single-variable A/B testing), and [image-models-guide.md](skill/ai-image-production/references/image-models-guide.md) (8 image model families, zero static prices).
- Integrated community & open-source best practices: Pixel-Lock layered pipeline (`BiRefNet/Bria RMBG → FLUX Fill/Kontext scene-only → IC-Light → denoise 0.20–0.35 + tile upscale`), 6–7 slide CTR/CVR gallery sequence, `~375px` mobile squint check, and 5 high-risk AI `2x` human review zones.
- Added zero-required-dep [scripts/image_qa_kit.py](skill/ai-image-production/scripts/image_qa_kit.py) (`env | plan | probe | scaffold`), upgraded `image_suite.template.json` to schema `1.1` (`pre_gen_checked: false`, `claim_evidence`, `market_context`, `max_width_px`/`auto_wrap`), and unified `tools/validate_skill.py` on SSOT.

### 简体中文
- 新增垂类与物理防幻觉手册、产前对标与 7 维静态本地化（含 NZ 右舵、Wave 1–3 返修与 CTR/CVR 漏斗诊断）以及 8 大生图模型家族实战手册（零静态单价）。
- 融合开源与社区精华：分层像素锁流水线、主图 CTR vs 辅图 CVR 6–7 格图序、`~375px` 手机眯眼测试与 5 大 AI 高危 `2×` 人工复核区。
- 新增 `scripts/image_qa_kit.py`（`env | plan | probe | scaffold`），升级 `image_suite.template.json` 至 Schema `1.1` 并统一 `validate_skill.py` 为单源校验。

## [0.1.0-beta] - 2026-12-21
### English
- Initial scaffold for standalone static e-commerce product image skill (`ai-image-production`): lean `SKILL.md` with explicit 3-way routing boundaries and verbatim section-level shared-rule citations (zero duplication), 3 core references, `image_suite.template.json`, `evals/`, and zero-dep `tools/`.

### 简体中文
- 建立纯静态电商商品图技能（`ai-image-production`）初始骨架：精简 `SKILL.md` 与明确三方排除边界、按技能名和精确章节引用共用规则、3 份核心参考卡、标准模板、评估集与零依赖校验/测试/打包工具。
