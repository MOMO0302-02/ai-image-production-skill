# 电商生图模型家族选型、静图增量与避坑

> `last_verified: 2026-12-22`（零静态单价）。通用基础语法与计费防雷见 `ai-video-production` `model-field-guide.md` §一与 `capability-routing.md` §三；本卡仅维护纯静图选型判断与静图专有增量。下单前实查实时 Schema 与报价，单次任务只参考选中的 1–2 个模型防语法串味。

## 一、按静态电商场景选型（先跑 1 张样图过 QA 再放量）

| 电商静图场景 | 推荐模型家族 | 能力 ID | 切换判据 |
| :--- | :--- | :--- | :--- |
| 纯白底主图 / 多图锁品换景 | Nano Banana 3、FLUX.1 Kontext | `image.realism_reflock` | 样图 `2×` 验字与白底抠边不稳即切分层像素锁 |
| 透明玻璃 / 强反光金属 / 密字包装 | ComfyUI 分层像素锁（[composition-and-typography.md](./composition-and-typography.md) §三） | `image.brand_commercial` | 反向蒙版锁原商品像素，防纯文生图变形改字 |
| 无真人脸极密英文包装 / 信息图底版 | GPT Image（1.5/2.6）、Ideogram 4.6、NB3 `2K/4K` | `image.dense_text` | `NB3 2K/4K` 验字错字时升用 `GPT Image 2.6`（**禁传外部真人脸**） |
| 详情页长图 / 中文大字 / 微距 | Kling 4.0 Long-Image、Seedream（4.5/5.0/5.5） | `image.dense_text` / `image.brand_commercial` | Long-Image 切片导出（宽 `750/790px`，单片 `<=1500px`） |
| 多色 SKU 换色 / 测款变体 | FLUX 3 Klein、Qwen Image Edit、Ideogram Colorways | `image.brand_commercial` | 按单张实扣成本与一次通过率择优 |
| 品牌 Hero 氛围大片 / 编辑封面 | Midjourney v7（`--oref`）、Seedream 5.5 | `image.brand_commercial` | **严禁冒充真实买家秀或 Amazon 1:1 包装精修** |
| 矢量图标 / 静图超分 | Recraft（含 Crisp Upscale） | `image.brand_commercial` | 输出 SVG 供叠字层；超分后 `2×` 验字防过锐 |

## 二、静图专有参数增量与锁句

- **Nano Banana 3**：静图套图用 `1K`/`2K`（密字按需 `2K/4K`），获批 `IMG01` 放 `ref[0]`；局部 `mask_url` 传实底 JPEG/PNG。
- **Seedream / FLUX / Midjourney / Kling / Qwen**：`Seedream` 透明底仅 `PNG`（`5.5` 留意参考图加价）；`FLUX Kontext/Fill` 换景只写环境与光位，`FLUX 3 Klein` 精确改字设 `enhance_prompt=false`；`Midjourney v7` `--oref <URL> --ow <单一整数>`（禁范围串）；`Kling Long-Image` 守底图零烘焙营销字并切片 `<=1500px`；`Qwen Image Edit` 按「保持主体 → 换景 → 调光」写指令；`ComfyUI` 自托管免外部 API 费。
- **跨模型静图铁律**：画幅/分辨率/透明底一律走原生参数不写正文；多轮编辑必写保底锁句（换色只允许指定区域按目标色名+`#HEX` 改色，锁死其余区域、原生印字、轮廓与机位）；所有付费样图与批产须先获预算批准，提交未知时先核账本禁盲重试。
