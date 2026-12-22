# 静态商品图独立 QA 门禁与洁净交付

> **门禁定位**：本门禁仅检验静态商品图的画质、白底纯度、排版层级、色准、物理真实与合规口径，不引入任何视频类检查项。

## 一、4 大静图独立 QA 门禁

### 1. 技术规格与移动端 `375px` 可读门禁
- 像素宽高与画幅比 100% 匹配目标平台（例：Amazon 主图推荐 `2000×2000`，小红书 `1242×1660` 或 `1080×1440`）；
- 色彩空间确认为 `sRGB`（严禁 `CMYK` 误导出），无色带、明显锯齿、拉伸变形或重度压缩块；
- 所有含文案辅图与全套轮播页均须生成 **`375px` 手机屏宽预览**（覆盖全部页面不截断），逐页核验文字完整可读且对比度 `>=4.5:1`；单文件体积符合平台上限。

### 2. 纯白底与主体占比门禁（白底主图必查）
- 纯白底主图交付目标为 `RGB(255,255,255)`（零灰雾、零色偏、零脏斑；注：`image_qa_kit.py` 自动化探针对 JPEG 压缩采用边缘容差检测，交付前仍须人工确认边缘无明显灰雾）；
- **Amazon 主图占比 `>=85%`（推荐紧凑裁切 `85%–90%`）；通用平台 `80%–88%`**，边缘完整无截断；
- 保留真实柔和接地影，拒绝生硬纯黑投影或无影悬空贴纸感。

### 3. 保真、5 大 AI 高危人工 `2×` 复核与合规门禁
- **5 大高危区强制放大 `2×` 人工复核**：① 手持人手与指节；② 透明玻璃/液体折射；③ 镜面与高光金属反射；④ 接触阴影与抠图杂边；⑤ **全部实物标牌与包装小字（即便清单标 `has_brand_text=false` 亦须对照原图与成品双核 `2×` 验字，防止漏标洗白）**；保真标准引用 `ai-video-production` `references/craft-realism-and-physics.md` §一。
- **声明、图价、仿标、排版与防遮挡核验**：声明与定价算术执行 [verticals-and-realism.md](./verticals-and-realism.md) §三（禁 AI 刻度当证据，机算组合价上下限尾数）；**清零配饰/鞋履/背景第三方仿标**；**底卡/角标不压产品核心部件与织标**；逐页核验叠字无错别字、无词中截断、无丢空格、无缺字豆腐块且符合平台安全区。

### 4. 多 SKU 批一致性门禁
- 将同套主图、辅图与多色变体排成一张**网格接触表（建议 `6px` 防串边间距）**横向巡检：
  - 色温、光位、阴影方向、镜头高度与主体缩放比例是否统一；
  - 包装盒样式、配件数量、颜色与目标 SKU 实拍原图是否 1:1 对应（件数守恒）；
  - 跨国版本币种、计量单位与法定披露标识是否单市场纯净不混用。

## 二、抽卡止损、Wave 1–3 返修与洁净交付目录

- **止损上限**：单张底图最多抽 **3 次**；同一瑕疵位置连翻 **2 次**立即停抽，改构图、换参考图、切分层像素锁路线或换图像模型（如切 `image.dense_text`）；整套套图终审返修最多 **2 轮**。分级返修顺序见 [references/localization-and-benchmark.md](./localization-and-benchmark.md)「三、Wave 1–3 静态图分级返修漏斗」。
- **视频+图文双发协作**：双发任务与视频轨共享 `hero_refs` 并**各自独立验收**——本技能仅管静图轮播交付（按 [ecom-platform-specs.md](./ecom-platform-specs.md) 核验画幅、TikTok `safe_bottom >= 180px` 与底部 `384px` UI 避让、防遮挡、`2×` 验字、`6px` 拼板与 `375px` 预览），不动已有视频文件；视频制作、分辨率与模型规则一律转 **`ai-video-production`**。
- **洁净交付分层与串行版本保护**（不含过程废稿、临时脚本或明文凭据；返修顺延版本号不覆盖历史已审包，多 Agent 批产由单一写者串行落盘交付）：
  - `01_white_bg/`：最终纯白底主图（按 `<suite_id>_<SKU>_<shot_id>_<role>_<WxH>.<ext>` 命名）；
  - `02_hero_scenes/`：场景主图与封面图；
  - `03_pdp_gallery/`：静图商详切片、卖点拆解图或图文轮播成片；
  - `04_overlays_source/`：无字底图、叠字 SVG/设计源稿与 `image_suite.json`、`qa_grid.jpg`、`mobile_375_preview.jpg`。

## 三、`scripts/image_qa_kit.py` 自动化静图工具

```powershell
python -X utf8 scripts/image_qa_kit.py env --json
python -X utf8 scripts/image_qa_kit.py scaffold --platform amazon_us --out ./suite_out
python -X utf8 scripts/image_qa_kit.py plan ./suite_out/image_suite.json
python -X utf8 scripts/image_qa_kit.py probe ./01_white_bg --role white_bg_main --platform amazon_us --grid ./04_overlays_source/qa_grid.jpg --mobile-preview ./04_overlays_source/mobile_375_preview.jpg
```

- `env` 自动检测 Pillow/`raqm`/WebP/NumPy 与系统/Playwright Chromium **真实可执行文件**（零子进程扫描 `PLAYWRIGHT_BROWSERS_PATH` 与默认缓存，避免仅有 Python 模块无浏览器时误判就绪）；**无 `raqm` 且无可用浏览器二进制时对阿语 RTL/泰语返回 `fail_closed_refuse`**，防止乱码错排。
- `probe` 自动拦截 `CMYK`、**非 sRGB 内嵌 ICC**（`NON_SRGB_ICC_PROFILE`；缺 ICC 仅告警 `MISSING_ICC_PROFILE`）、解码失败、缺像素后端（Fail-Closed 返回 `PIXEL_CHECKS_UNAVAILABLE`）、分辨率不足与社媒画幅错配（支持淘宝 `750/790px` 变高模块切片 `200–1500px`）、**格式区分纯白底（无损 PNG/VP8L 严控 `RGB(255,255,255)`，有损 JPEG/VP8 保留压缩容差）**、切边截断、**连通域主体占比（防双角黑点绕过）**与纯白无主体异常，并在显式传入 `--grid`/`--mobile-preview` 时输出 `6px` 拼板图与全量 `375px` 手机端预览。`plan` 额外支持可选多 SKU 星型锚定与组合价最小货币单位算术校验，并可通过 `plan --verify-delivery <dir>`（或 `probe --suite <json> --verify-delivery`）执行清单-交付文件 1:1 对账；`scaffold` 对轮播平台生成 `carousel_slide` 骨架并默认防覆盖（需 `--force`）。**人工 `2×` 验字/仿标复核仍不可由脚本替代签发**。
