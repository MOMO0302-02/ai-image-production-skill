# 电商生图模型家族使用方法、适用场景与避坑指南

> `last_verified: 2026-12-22`（零静态单价）。通用生图家族基础语法与计费防雷分别引用 `ai-video-production` 的 `references/model-field-guide.md` §一与 `references/capability-routing.md` §三；本卡仅维护纯静图电商选型、静图参数增量与专有工具。批跑前按目标通道实查实时 Schema 与价格表，**单次任务只参考选中的 1–2 个模型防语法串味**。

## 一、按静态电商场景快速选型（先跑 1 张样图过 QA 再放量，不达标即切备选）

| 电商静图场景 | 推荐模型家族 | 能力 ID | 验收与切换判据 |
| :--- | :--- | :--- | :--- |
| **纯白底主图 / 多图锁品换景** | **Nano Banana 3**、**FLUX.1 Kontext** | `image.realism_reflock` | 样图 `2×` 验字与白底/抠边通过；不稳即切分层像素锁 |
| **透明玻璃 / 强反光金属 / 密字包装换景** | **ComfyUI 分层像素锁**（见 `composition-and-typography.md` §三） | `image.brand_commercial` | 反向蒙版锁死原商品像素，避免纯文生图改写几何与小字 |
| **无真人脸极密英文包装 / 复杂信息图底版** | **GPT Image（1.5 / 2.6）**、**Ideogram 4.6**、**NB3 2K/4K** | `image.dense_text` | `NB3 2K/4K` `2×` 验字出现错字时升用 `GPT Image 2.6`（禁传外部真人脸） |
| **电商详情页长图 / 中文大字 / 高光微距** | **Kling 4.0 Long-Image**、**Seedream（4.5 / 5.0 / 5.5）** | `image.dense_text` / `image.brand_commercial` | `Long-Image` 出详情页竖长图后按 `750px/790px` 切片（单片 `<=1500px`）；`Seedream` 规则见共用指南 §一 |
| **多色 SKU 换色 / 测款变体** | **FLUX 3 Klein**、**Qwen Image Edit**、**Ideogram Colorways** | `image.brand_commercial` | 按单张实扣成本与一次通过率择优；全套仍须通过静图 QA 门禁 |
| **品牌 Hero 氛围大片 / 编辑感封面** | **Midjourney v7**（配 `--oref`）、**Seedream 5.5** | `image.brand_commercial` | 仅用于品牌氛围与审美封面；**严禁用于冒充真实买家秀或 Amazon 1:1 像素锁包装精修** |
| **矢量图标 / 卖点徽章 / 静图超分** | **Recraft（含 Crisp Upscale）**、通用图像超分工具 | `image.brand_commercial` | 输出干净 SVG 图标供矢量叠字层使用；超分后须 `2×` 复核文字与边缘无过锐畸变 |

## 二、生图模型家族静图增量与避坑（基础语法见 `ai-video-production` `model-field-guide.md` §一）

1. **Nano Banana 3（`NB3`）**：静图套图优先 `1K`/`2K`（密字按需升 `2K/4K`），同系变体把单一获批 `IMG01` 放 `ref[0]`；局部 `mask_url` 编辑传实底 JPEG/PNG。
2. **GPT Image（`1.5 / 2.6`）**：用于 `NB3` `2×` 验字仍失真的无真人脸密字包装与 POD 印花，优先 `2.6`，**严禁传入外部真人/博主脸**。
3. **Seedream（`4.5 / 5.0 / 5.5`）**：透明底仅限 `PNG`（选 `JPEG` 无效）；画幅与分辨率一律走原生参数不写进正文；注意部分网关 `5.5` 按参考图加价。
4. **FLUX 家族（`Kontext/Fill`、`FLUX.2`、`FLUX 3 Klein`）**：`Kontext/Fill` 换景只写环境与光位不重述商品外观；`FLUX 3 Klein` 在网关支持时对精确锁字/改字设 `enhance_prompt=false`（直连 API 按实时 Schema 核实）。
5. **Midjourney v7**：`--oref <URL> --ow <单值>` 必须传单一整数（如 `100`/`400`/`1000`，禁传区间字符串）；不冒充粗糙素人随手拍，不做 Amazon 1:1 包装精修。
6. **Kling 4.0 Long-Image**：专攻详情页竖长图底版，仍须遵守底图零烘焙营销文字（卖点与价格走矢量层）并按目标平台宽度（如 `750px`/`790px`）与单张高度 `<=1500px` 模块切片导出。
7. **Ideogram（`3.0 / 4.x`）**：适于瓶/盒内嵌字标与 Colorways 单变量换色；大段卖点文案与参数表仍交矢量层叠加。
8. **Recraft & Qwen Image Edit**：`Recraft` 输出 SVG 图标/徽章喂给叠字层；`Qwen Image Edit` 按 `保持主体不变 → 替换背景 → 调整光影` 写指令，所有测款变体仍须全量过 QA。
9. **ComfyUI 本地分层像素锁**：透明玻璃、强反光金属与密字包装直接按 [composition-and-typography.md](./composition-and-typography.md) §三流水线执行（自托管免外部 API 调费，不含本地 GPU/电费）。

## 三、跨模型通用 4 条避坑原则

1. **参数归参数，正文归画面**：画幅比例、分辨率、透明底格式和批数量一律走接口/界面原生参数，不写进 Prompt 正文。
2. **多轮编辑必写保底锁句**：锁定所有非目标属性——普通换景/局部修改明确“保持原商品轮廓、印字、配色与角度不变”；单变量换色（如 `Colorways`）时明确仅允许指定区域按目标色名与 `#HEX` 改色，其余区域、原生印字、轮廓与机位保持不变。
3. **堆词反噬**：摒弃 `8K`、`hyperrealistic`、`masterpiece` 等空泛词与 5 类假光毒词（引用 `ai-video-production` 的 `references/craft-realism-and-physics.md` §一）。
4. **实查计费陷阱与先批后测**：按 `ai-video-production` `references/capability-routing.md` §三核对参考图加价、分辨率阶梯加价与默认参数陷阱；所有付费样图与批产均须先报预算获明确批准再调，提交结果未知时查账本确认前严禁盲重试。
