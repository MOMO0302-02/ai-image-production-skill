# 静态商品图独立 QA 门禁与洁净交付

> **门禁定位**：本门禁仅检验静态商品图的画质、白底纯度、排版层级、色准、物理真实与合规口径，不引入任何视频类检查项。

## 一、4 大静图独立 QA 门禁

### 1. 技术规格与移动端 `375px` 可读门禁
- 像素宽高与画幅比 100% 匹配目标平台（例：Amazon 主图推荐 `2000×2000`，小红书 `1242×1660` 或 `1080×1440`）；
- 色彩空间确认为 `sRGB`（严禁 `CMYK` 误导出），无色带、明显锯齿、拉伸变形或重度压缩块；
- 辅图/信息图缩至 **`~375px` 手机屏宽**（眯眼测试）仍一眼可读主标题与核心卖点；单文件体积符合平台上限。

### 2. 纯白底与主体占比门禁（白底主图必查）
- 采样四角与四边背景像素，纯白底主图必须为 `RGB(255,255,255)`（零灰雾、零色偏、零脏斑）；
- **Amazon 主图占比 `>=85%`（推荐紧凑裁切 `85%–90%`）；通用平台 `80%–88%`**，边缘完整无截断；
- 保留真实柔和接地影，拒绝生硬纯黑投影或无影悬空贴纸感。

### 3. 保真、5 大 AI 高危人工 `2×` 复核与合规门禁
- **5 大高危区强制放大 `2×` 人工复核**：① 手持人手与指节；② 透明玻璃/液体折射；③ 镜面与高光金属反射；④ 接触阴影与抠图杂边；⑤ 密集包装印刷小字/Logo（保真标准引用 `ai-video-production` 的 `references/craft-realism-and-physics.md`「一、首帧生图 6 层公式与防贴纸融合」）。
- 严禁把 AI 生成的卷尺刻度、秤盘读数或虚构成分表小字作为参数证据；
- **声明、图价与资质核验**：无证产品禁写医疗/治愈词与夸大对比；所有数据/功效文字需有 `claim_evidence` 实证来源；**展示套装件数必须与标价/阶梯价严格一致（无未核实划线对比价）**；所有叠字无错别字、无溢出截断、不压平台安全区。

### 4. 多 SKU 批一致性门禁
- 将同套主图、辅图与多色变体排成一张**网格接触表（建议 `6px` 防串边间距）**横向巡检：
  - 色温、光位、阴影方向、镜头高度与主体缩放比例是否统一；
  - 包装盒样式、配件数量、颜色与目标 SKU 实拍原图是否 1:1 对应（件数守恒）；
  - 跨国版本币种、计量单位与法定披露标识是否单市场纯净不混用。

## 二、抽卡止损、Wave 1–3 返修与洁净交付目录

- **止损上限**：单张底图最多抽 **3 次**；同一瑕疵位置连翻 **2 次**立即停抽，改构图、换参考图、切分层像素锁路线或换图像模型（如切 `image.dense_text`）；整套套图终审返修最多 **2 轮**。分级返修顺序见 [references/localization-and-benchmark.md](./localization-and-benchmark.md)「三、Wave 1–3 静态图分级返修漏斗」。
- **洁净交付分层**（不含过程废稿、临时脚本或明文凭据）：
  - `01_white_bg/`：最终纯白底主图（按 SKU 命名）；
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

- `env` 自动检测 Pillow/`raqm`/WebP/NumPy/Chromium；**无 `raqm` 且无浏览器时对阿语 RTL/泰语返回 `fail_closed_refuse`**，防止乱码错排。
- `probe` 自动拦截 `CMYK`、分辨率不足、非纯白边缘、切边截断、主体占比越界与纯白无主体异常，并在批量目录输出 `6px` 拼板图与 `375px` 手机端预览。
