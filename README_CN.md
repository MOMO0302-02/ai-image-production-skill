<h1 align="center">🖼️ ai-image-production-skill</h1>

<p align="center">
  供应商无关的 AI 与混合流<strong>纯静态电商商品图</strong>生产系统（面向 Coding Agent）。
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-v0.3.4--beta-orange" />
  <img alt="Stage" src="https://img.shields.io/badge/stage-Beta-yellow" />
  <img alt="Evals" src="https://img.shields.io/badge/evals-6%20scenarios%20%7C%2030%20%2B%2016%20triggers-brightgreen" />
  <img alt="SKILL.md" src="https://img.shields.io/badge/SKILL.md-45%20lines-informational" />
  <img alt="Tests" src="https://img.shields.io/badge/tests-116%2F116%20strict-success" />
</p>

---

一个专注**纯静态电商商品图套组**的独立 Skill 研发仓库，覆盖纯白底主图、场景主图、静图商详详情页套图、小红书/IG 纯静图图文轮播、活动海报/横幅与多 SKU 批产一致性（PNG / JPG / WebP，`sRGB`）。唯一可分发包位于 [skill/ai-image-production/](skill/ai-image-production/)，可直接安装到 Claude Code、Antigravity、Codex、Cursor、OpenCode 与 Magpie。

> **Beta 公测版说明（`v0.x-beta`）**：当前处于公开测试阶段（正式版再切 `v1.0.0`），完整中英文版本更新说明见 [CHANGELOG.md](CHANGELOG.md)。

## 三方职责边界：静图 vs 视频 vs 私域运维

| 最终交付物 | 归属 Skill |
| :--- | :--- |
| 纯白底主图、场景主图、静图商详套图、图文轮播、静态海报（PNG/JPG/WebP） | **`ai-image-production`** |
| 短视频、视频首帧（`K01..Kn`）、视频封面/缩略图、静音动态商详主图 MP4 | [`ai-video-production`](https://github.com/MOMO0302-02/ai-video-production-skill) |
| 私域后台、吉祥物头像、广告消耗附件截图、内部成品仓 | 对应私域运维 Skill |

真品防白牌、去 5 类 AI 假光毒词、`2×` 验字、跨国合规口径与 `image.*` 图像能力路由均**按技能名与精确章节标题引用** `ai-video-production`，不重复拷贝维护两份。

## 核心能力（v0.3.4-beta）

- **盲测瘦身 35.5%、真品源链硬门禁与脚本清注释（v0.3.4-beta）**：精简核心 Markdown（`35,085 B → 22,647 B`，`SKILL.md` `45` 行 / `2,752` 字符），完整保留产前高热对标与评论痛点反哺流程；明确商品须真实在售且具可核实原始电商链接（严禁 AI 虚构无货源商品）；清理 `scripts/image_qa_kit.py` `2` 条非豁免注释（迁至 `docs/ADR_SCRIPTS.md`，**`116/116`** 严格测试全过）。

- **校验器脱敏扩展与 `image_qa_kit.py` 引擎升级（v0.3.2-beta）**：`validate_skill.py` 纳入 `evals/` 脱敏扫描；`image_qa_kit.py` 新增 Playwright 真实二进制检测、多 SKU 星型锚定与 `Decimal` 组合价算术校验、纯 Python ICC sRGB 解析、格式区分白底容差、8 连通域占比防双点绕过、社媒画幅与淘宝 `750/790px` 切片、轮播 `scaffold --force` 及 `plan --verify-delivery` 1:1 对账（**`116/116`** 严格测试全过）。

- **双模型逐字对抗审计精修（v0.3.1-beta）**：经 `Gemini 4 Neon` × `codex/gpt-6.3-astra` 两轮复审落盘 10 文件 / 22 条共识改写（**双方全部 `PASS` / 0 blocker**）：明确 Amazon 主图为零后加营销文字并保留真品原生印字与 `2×` 验字，补齐 `Colorways` 单变量换色例外，统一 `cold_sku_swap_candidate` 双端缺需求判定，完成 `image_qa_kit.py` 三处外科修复（24B 纯头部 PNG 阻断、提示词词根安全化、`375px` 预览不截断），并注明 `Playwright/Chromium` 检测边界。

- **高转化图序、构图与分层像素锁**（[composition-and-typography.md](skill/ai-image-production/references/composition-and-typography.md)）：主图管点击（CTR）vs 辅图/A+ 管转化（CVR）6–7 格图序、Amazon 主图 `>=85%` 紧凑填充与零文字规范、`~375px` 手机眯眼可读性检查、4 级制作路线路由，以及 **`BiRefNet/Bria RMBG → FLUX Fill/Kontext（只描述环境不重复写商品）→ IC-Light 物理重打光 → denoise 0.20–0.35 低重绘融合 + 分块超分`** 分层像素锁流水线。
- **8 大生图模型家族实战手册**（[image-models-guide.md](skill/ai-image-production/references/image-models-guide.md)）：零静态单价汇总 **Nano Banana 3**、**GPT Image（1.5/2.6）**（严禁传外部真人脸）、**Seedream（4.5/5.0/5.5）**（透明底仅 PNG，不把 `4K`/`1:1` 写进正文）、**FLUX（Kontext/Fill/2/3 Klein）**（注明网关 `enhance_prompt` 开关差异）、**Midjourney v7**（单值 `--ow`）、**Ideogram**、**Recraft**（SVG 图标）、**Qwen Image Edit** 与本地 **ComfyUI** 用法与避坑。
- **6 大高难静态垂类与合规**（[verticals-and-realism.md](skill/ai-image-production/references/verticals-and-realism.md)）：服饰手性/半宽全围换算、食品 `3800K–4500K` 暖中性光例外、美妆中性光试色防偏色、大家电 `24–26mm` 防微缩尺度锚点、潮玩/盲盒 `2×` 彩盒保真、POD `Mockup / Preview`（仅放辅图/描述，禁上 Amazon 主图）、物理防幻觉、件数守恒与图价/商标卫生。
- **全平台规格、7 维静态本地化与投后漏斗**（[ecom-platform-specs.md](skill/ai-image-production/references/ecom-platform-specs.md) · [localization-and-benchmark.md](skill/ai-image-production/references/localization-and-benchmark.md)）：Amazon、淘宝/天猫、小红书 `3:4`、IG `4:5`、TikTok 图文 `9:16`、Shopee/Lazada/Shopify 规格；产前对标与评论痛点反哺；7 维本地化（含 UK/AU/NZ 右舵、公制/单币种、德法西扩框、阿语 RTL `<bdi>` Fail-Closed、泰语 `line_height >= 1.35`、禁原生国旗 Emoji）；Wave 1–3 返修（`IMG01` 损坏从原图重生成）；以及高曝光低 CTR / 高 CTR 低 CVR 单变量 A/B 测图。
- **可执行零必装依赖静图 QA 工具**（[scripts/image_qa_kit.py](skill/ai-image-production/scripts/image_qa_kit.py) · [qa-and-delivery.md](skill/ai-image-production/references/qa-and-delivery.md)）：提供 `env | plan | probe | scaffold` 四个子命令，自动调用 Pillow/NumPy 拦截 `CMYK`、分辨率不足、Amazon 非严格 `1:1` / `<85%`、非纯白或半透明灰边、切边截断、近白商品低对比度与占比越界、批量尺寸混用与无证据数字/功效文案，并生成防自吞的 `6px` 拼板图与 `375px` 手机预览。

## 目录结构

```text
ai-image-production-skill/
├── skill/ai-image-production/           # 唯一可分发真源（9 文件）
│   ├── SKILL.md                         # 45 行精简总控与路由边界
│   ├── references/                      # 6 份按需专业参考卡
│   ├── scripts/image_qa_kit.py          # env | plan | probe | scaffold 工具
│   └── assets/templates/                # image_suite.template.json（Schema 1.1）
├── evals/
│   ├── evals.json                       # 6 类静图评估场景（30 条断言）
│   └── trigger_suite.json               # 16 题脱敏三向触发与边界测试集
├── tools/                               # 零依赖校验器、严测套件、确定性打包脚本
├── .github/workflows/release.yml        # GitHub Actions 自动发版工作流
├── CHANGELOG.md                         # 中英文双语版本更新说明
└── README.md / README_CN.md
```

## 快速校验与打包

```powershell
python -B -X utf8 tools/validate_skill.py
python -B -X utf8 tools/test_skill.py --strict
python -B -X utf8 tools/build_release.py --version 0.3.4-beta
```

`v0.3.4-beta` 实测结果：`validate_skill.py` **0 错**、`test_skill.py --strict` **`116/116` 全过（0 跳过）**、确定性发行包 **`37,699 B`**。
