# ai-image-production-skill 项目维护总规（AGENTS.md）

## 一、项目定位与唯一真源边界

- **项目使命**：独立研发、评估与发行通用、供应商无关的纯静态电商商品图生产 Skill —— **`ai-image-production`**。
- **物理隔离原则**：
  - `skill/ai-image-production/` 是**唯一可分发真源**，只放使用者需要的 `SKILL.md`、`references/`、`assets/`（及未来按需新增的 `scripts/`）。
  - `evals/`、`tools/`、`dist/` 及仓根文档（`AGENTS.md` / `README.md` / `README_CN.md` / `CHANGELOG.md`）**严禁放进 `skill/ai-image-production/` 内部**。
- **三方分流与共用引用**：
  - 纯静态商品图（白底主图、场景主图、静图商详套图、图文轮播、海报，PNG/JPG/WebP）归本仓；
  - 任何视频、视频首帧（`K01..Kn`）、视频封面/缩略图、静音动态商详 MP4 归 **`ai-video-production`**；
  - 公司私有后台、吉祥物头像、广告附件截图与成品仓归对应私域运维技能；
  - 跨技能共用规则（真品防白牌、去 5 类 AI 假光毒词、`2×` 验字、跨国合规、图像能力路由）**按技能名与章节引用，不重复复制两份**。

## 二、维护硬红线

1. **零业务绑定与零密钥泄露**：`skill/ai-image-production/` 内严禁出现私域公司名、本机绝对路径或明文密钥；凭据仅引用环境变量名。
2. **精简主控 `SKILL.md`**：保持 **`<= 80` 行 / `<= 4,000` 字符**（硬上限 `500` 行），`description` 必须同时写清适用与排除场景。
3. **每次改动必须通过校验与单测**：
   ```powershell
   python -X utf8 tools/validate_skill.py
   python -X utf8 tools/test_skill.py
   ```
4. **统一通过发版脚本打包**：严禁手动右键压缩，统一运行：
   ```powershell
   python -X utf8 tools/build_release.py --version <X.Y.Z-beta>
   ```
