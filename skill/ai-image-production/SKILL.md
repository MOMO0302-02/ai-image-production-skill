---
name: ai-image-production
description: >-
  Provider-agnostic static e-commerce product image production system covering
  white-background main photos (纯白底主图), scene hero images (场景主图), static PDP detail
  galleries (静图商详详情页套图), social image-only carousels (小红书/IG/TikTok/Facebook 纯静图图文轮播
  and static companion carousels paired with video), promo posters/banners (活动海报),
  multi-SKU batch color consistency, and static localization (PNG/JPG/WebP, sRGB, composition,
  vector overlays, and static QA). Do NOT use for videos, video keyframes (K01..Kn),
  video covers/thumbnails, or silent dynamic PDP MP4 videos (use ai-video-production),
  and do NOT use for company-private ops portals, mascot avatars, ad-spend attachments,
  or internal warehouses (use your private ops skill).
metadata:
  version: 0.3.2-beta
  stage: beta
---

# Universal AI Static Product Image Production System (Beta)

一套**供应商无关**的纯静态电商商品图生产手册，覆盖白底主图、场景主图、静图商详套图、图文轮播、海报与多 SKU 批产。

> **适用边界与冲突裁决**：`用户本轮要求 > 项目规约 > 私域运维技能 > 本通用默认`。交付 **PNG/JPG/WebP 静态商品图**时使用；Lookbook/参数对比/静物细节等适合静图的选题直走本技能不强行拍视频（视频+图文双发共享 `hero_refs`，本技能仅负责静图轮播及独立静图 QA）；视频/`K01..Kn`/封面/动态 MP4 转 **`ai-video-production`**。

## 一、按需加载参考卡

| 需求场景 | 参考文件 |
| :--- | :--- |
| 白底/场景/拆解/轮播构图、无字底图叠字层级与多 SKU 星型锁色 | [references/composition-and-typography.md](./references/composition-and-typography.md) |
| Amazon / 淘宝天猫 / 小红书 / IG / TikTok 图文 / Shopee / 独立站规格与格式 | [references/ecom-platform-specs.md](./references/ecom-platform-specs.md) |
| 6 大高难垂类（服饰/食品/美妆/家电/潮玩/POD）、物理防幻觉与定价商标 | [references/verticals-and-realism.md](./references/verticals-and-realism.md) |
| 产前对标与热度门禁、7 维静态本地化（RHD/RTL/泰语/截单）与 Wave 1–3 返修 | [references/localization-and-benchmark.md](./references/localization-and-benchmark.md) |
| 生图模型家族选型、静图参数增量与避坑 | [references/image-models-guide.md](./references/image-models-guide.md) |
| 静图独立 QA 门禁、多 SKU 拼板检查与洁净交付分层 | [references/qa-and-delivery.md](./references/qa-and-delivery.md) |

**模板与工具**：[assets/templates/image_suite.template.json](./assets/templates/image_suite.template.json) · [scripts/image_qa_kit.py](./scripts/image_qa_kit.py)（`env | plan | probe | scaffold`）

## 二、共用规则引用（按技能名与章节引用，不重复拷贝）

- **真品防白牌、去 5 类 AI 假光毒词、防贴纸 4 句融合与 `2×` 验字**：引用 `ai-video-production` 的 `references/craft-realism-and-physics.md` §一（仅用静图规范，不引入视频动作或光学柔化）。
- **跨国平台、节日截单、雷词、左右舵、单位币种、披露、声明商标与多语排版**：引用 `ai-video-production` 的 `references/localization-cn-and-global.md` §§一/二/三/五/六/七/八。
- **图像能力路由、计费防雷与基础生图语法**：引用 `ai-video-production` 的 `references/capability-routing.md` §§一–三（仅 `image.*`）与 `references/model-field-guide.md` §一。

## 三、4 条静图硬底线 & 3 步直出主流程

1. **付费先批 + 防双扣 + 零明文密钥**：所有付费生图/试跑须报预算获明确批准后再调；重跑前核账本防双扣；凭据仅走环境变量。
2. **真品保真 + 底图零烘焙营销字 + 算术实核**：禁 `unbranded` 与 5 类 AI 假光毒词；漏标实物亦 `2×` 验字并清零第三方仿标；营销文案/价格/参数走矢量层并机算组合价，禁 AI 刻度当证据。
3. **独立静图全量验收**：按 [qa-and-delivery.md](./references/qa-and-delivery.md) §一核验尺寸/`sRGB`/白底 `#FFFFFF`（白底主图）/占比/`2×` 验字/防遮挡/安全区/`375px` 可读性与多 SKU 一致性，绝不套用帧率、音频、LUFS 或 FFmpeg 视频探针。
4. **3 步直出**：① 形式先判 + 产前对标痛点 + `image_suite.json`（单 SKU 原图短边 `>=600px`，密字 `>=1000px`）→ ② 先验真并锁定单一获批 `IMG01`（`ref[0]` 星型批产，单图 `<=3` 抽/同位连翻 2 次止损）→ ③ 矢量叠字（复杂 RTL/泰语 Fail-Closed）+ 静图 QA 与 `6px` 拼板/`375px` 全量预览复核，按分层目录交付 PNG/JPG/WebP。
