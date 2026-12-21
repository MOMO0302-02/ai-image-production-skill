---
name: ai-image-production
description: >-
  Provider-agnostic standalone static e-commerce product image production system covering
  white-background main photos (纯白底主图), scene hero images (场景主图), static PDP detail
  galleries (静图商详详情页套图), social image-only carousels (小红书/IG 纯静图图文轮播),
  promo posters/banners (活动海报), multi-SKU batch color consistency, and static localization
  (PNG/JPG/WebP, sRGB, composition, vector overlays, and static QA). Do NOT use for videos,
  video keyframes (K01..Kn), video covers/thumbnails, or silent dynamic PDP MP4 videos
  (use ai-video-production), and do NOT use for company-private ops portals, mascot avatars,
  ad-spend attachments, or internal warehouses (use your private ops skill).
metadata:
  version: 0.3.0-beta
  stage: beta
---

# Universal AI Static Product Image Production System (Beta)

一套**供应商无关**的纯静态电商商品图生产手册，覆盖白底主图、场景主图、静图商详套图、图文轮播、海报与多 SKU 批产。

> **适用与排除边界**：最终交付为 **PNG / JPG / WebP 纯静态商品图** 时使用本技能；任何视频、视频首帧（`K01..Kn`）、视频封面/缩略图或静音动态商详 MP4 一律转 **`ai-video-production`**；公司私有后台、吉祥物头像、广告附件截图与内部成品仓转对应私域运维技能。

## 一、按需加载参考卡

| 需求场景 | 参考文件 |
| :--- | :--- |
| 白底/场景/拆解/轮播构图、无字底图叠字层级与多 SKU 星型锁色 | [references/composition-and-typography.md](./references/composition-and-typography.md) |
| Amazon / 淘宝天猫 / 小红书 / IG / TikTok 图文 / Shopee / 独立站规格与格式 | [references/ecom-platform-specs.md](./references/ecom-platform-specs.md) |
| 6 大高难垂类（服饰/食品/美妆/家电/潮玩/POD）、物理防幻觉与定价商标 | [references/verticals-and-realism.md](./references/verticals-and-realism.md) |
| 产前对标与热度门禁、7 维静态本地化（RHD/RTL/泰语/截单）与 Wave 1–3 返修 | [references/localization-and-benchmark.md](./references/localization-and-benchmark.md) |
| 8 大生图模型家族（NB3/GPT Image/Seedream/FLUX/MJ/Ideogram/Recraft/Qwen/ComfyUI）用法与避坑 | [references/image-models-guide.md](./references/image-models-guide.md) |
| 静图独立 QA 门禁、多 SKU 拼板检查与洁净交付分层 | [references/qa-and-delivery.md](./references/qa-and-delivery.md) |

**模板与工具**：[assets/templates/image_suite.template.json](./assets/templates/image_suite.template.json) · [scripts/image_qa_kit.py](./scripts/image_qa_kit.py)（`env | plan | probe | scaffold`）

## 二、共用规则引用（按技能名与章节引用，不重复拷贝）

- **真品防白牌、去 5 类 AI 假光毒词、防贴纸 4 句融合与 `2×` 验字**：引用 `ai-video-production` 的 `references/craft-realism-and-physics.md`「一、首帧生图 6 层公式与防贴纸融合」（仅用静图规范，不引入视频动作或光学柔化）。
- **跨国平台口径、节日窗口与截单红线**：引用 `ai-video-production` 的 `references/localization-cn-and-global.md`「一、国内平台与欧美 / 东南亚 / 日韩 / 中东 / 拉美速查」与「二、发帖日节日锚定与截单硬红线（Publish-Date Anchoring）」。
- **图像能力路由、实时查池让路与预算控制**：引用 `ai-video-production` 的 `references/capability-routing.md`「一、10 类生产能力 + `video.sandbox_probe`」（仅 `image.*`）与「二、四级选型裁决与动态让路」。

## 三、4 条静图硬底线 & 3 步直出主流程

1. **付费前报预算 + 防双扣**；**绝不写明文密钥**（凭据仅走环境变量）。
2. **真品保真 + 底图零烘焙文字**：禁用 `unbranded` 与 5 类 AI 假光毒词（含否定句）；文案、价格与参数表走矢量/代码层，禁 AI 刻度当参数证据。
3. **独立静图验收**：只验尺寸/`sRGB`/纯白底 `#FFFFFF`/占比/`2×` 验字/多 SKU 一致性，绝不套用帧率、音频、LUFS 或 FFmpeg 视频探针。
4. **3 步直出**：① 产前对标与痛点 + `image_suite.json`（单 SKU 原图短边 `>=600px`，密字 `>=1000px`）→ ② 先验真 `IMG01`（`ref[0]` 星型批产，单图 `<=3` 抽/同位连翻 2 次止损）→ ③ 矢量叠字（复杂 RTL/泰语 Fail-Closed）+ 静图 QA 与 `6px` 拼板复核，按分层目录交付 PNG/JPG/WebP。
