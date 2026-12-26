# 11｜机器合同、改动联动与构建验证

> 适用阶段：大纲定稿 → 用户确认 → 逐页生成 → 渲染检查 → 后续改版。
> 目标：让「大纲 → 代码 → PPTX」之间可校验；让一处结构调整能追到所有受影响页面；让确认副本、渲染命令、字体和验证不依赖某一个操作系统。
> 原则：**`outline/full-outline.md` 仍是给人看、给用户确认的唯一叙事主文件；`outline/outline.json` 是它派生出来的机器合同，不另起一套叙事。**

## 1. 两类文件，各管什么

| 文件 | 作用 | 谁说了算 |
|---|---|---|
| `outline/full-outline.md` | 完整大纲、逐页规格卡、视觉系统、用户确认对象 | 叙事、文案、结构以它为准 |
| `outline/outline.json` | 机器合同：大纲哈希、设计 tokens、稳定页 ID、必含数字/标签、笔记、跨页引用、可访问性、生成对账字段 | 必须与当前 md 同步；不参与用户阅读验收 |
| `outline/approval.json` | 用户确认回执：确认时的 md 版本、哈希、明确确认的原话 | **在 md 之外**保存；不得把文件自身哈希写进自己 |
| `build/qa/template-report.md` | 模板体检：母版/版式/主题/占位符/字体 | 有模板才需要 |
| `build/qa/build-verify.json` | 生成后的机器对账原始结果 | 与 `latest-report.md` 一起留档 |

- md 里不要把「确认基线 sha256」写成需要随每次编辑更新的字段；否则文件一改，里面记的 hash 就失效，无法自洽。
- 任何 md 内容变更（含标题、页序、引用）后：改 md → 改 `outline.json` 的对应内容/哈希 → 重算新哈希 → 旧的 `approval.json` 立即失效。**不得继续使用旧确认**。
- 只改排版参数、且不触碰用户确认的叙事/结构时，先在 `outline.json`/脚本里记录；若同时改了 md 文案，按上一行重新确认。

## 2. 从大纲生成机器合同（生成前两次校验）

### 2.1 派生 `outline/outline.json`

复制 `templates/outline.json` 到项目的 `outline/outline.json`。以已完成对话与 `full-outline.md` 为来源，逐页填写：

- `version`：与 md 的版本号一致；`outline_path`：通常 `outline/full-outline.md`；`outline_sha256`：当前 md 的真实哈希；
- `design_tokens.fonts`：先运行 `python scripts/detect_ppt_env.py --json`。用户模板指定字体优先；否则用其返回的 `fonts.cjk` / `fonts.latin`（也可以手选它报出的 `available` 字体）。**不要把某种平台没有的字体写成默认值**。
- `design_tokens.colors` / `font_sizes`：来自本案最终视觉方向和 tokens，不是示例默认色。
- `slides[]`：一个上屏/隐藏页面一条，字段和 md 逐页规格卡对应。`title` 写结论式标题；`hidden` 如实标记；`notes` 写口播稿。
- `slides[].id`：**稳定 ID**（如 `P04`、`Q01`、`APPX-A`）。一旦该页进入过 PPTX 或已发给用户，就不得因插页/重排/删页而改旧 ID，也不要为了连续编号全篇重编。新页使用未占用 ID；输出顺序由数组顺序决定。
- `required_numbers` / `required_labels`：本页生成后必须能抓到的关键数字/标签（不含单位时按生成文本中实际出现的写法填，脚本会按文字包含判断）。
- `accessibility`（可见页建议必填）：
  - `reading_order`: 本页主要形状的 `shape.name`，按读者理解顺序列出；
  - `alt_text`: 对图表/图片/关键图示写「结论 + 关键数据」；不要写“图表1”；
  - `decorative`: 纯装饰形状名单（不得再进 reading_order）。
- `refs`：本页承接/引用的其他 page id；`trace` 和 `trace_ids`：核心结论到材料来源/页面之间的追溯。
- `design_tokens.font_sizes.small`：必须 ≥ 11（硬底线）；如模板需要更小，先重排版而不是降低合同。

写完先跑：

```bash
python scripts/outline_contract.py validate outline/outline.json \
  --outline-md outline/full-outline.md --require-notes --require-accessibility --json
```

它验证 JSON 结构、必填字段、稳定 ID 唯一、引用闭环、当前 md 哈希和可访问性字段；`--outline-md` 不给时只做弱校验（不核对哈希）。

### 2.2 用户确认与外部回执

**只有用户通过结构化提问或消息明确确认当前大纲/明确授权直接生成，才创建回执。** 沉默、跳过问题、`[默认采用]` 都不是确认；不得把模型自己的推断写进 `evidence`。

1. 给用户看最终 `full-outline.md`，收齐其修改意见并完成修改；确认后不再 silently 改内容。
2. 复制 `templates/outline-approval.json` 到 `outline/approval.json`：
   - `outline_version` 与 md 的版本一致；
   - `outline_sha256` 用 `python scripts/outline_contract.py hash outline/full-outline.md` 重算后填入（**不是**用旧值）；
   - `confirmed_by: "user"`；`confirmed_at` 用带时区的当前时间；
   - `evidence`: 逐字摘录用户确认/授权的原话（如“确认可以生成”）；直接授权时 `authorized_scope` 写清范围；
3. 生成前跑硬闸门：

```bash
python scripts/outline_contract.py validate outline/outline.json \
  --outline-md outline/full-outline.md --approval outline/approval.json \
  --require-approved --require-notes --require-accessibility --json
```

- `APPROVAL_REQUIRED`：缺回执；`OUTLINE_HASH_MISMATCH` / `APPROVAL_OUTLINE_CHANGED`：md 改过但仍用旧 hash；
- 任何一项非零退出即不得进入批量生成；只对用户说“我以为你默认了”不能补成确认，重新确认。
- 回执只证明「该 hash 的这版大纲」；布局/字体/排版按这份大纲里写的 tokens 和用户意见执行，不能趁生成换结构。

## 3. 改版联动：先 diff 影响，再改所有落点

修改已有 PPT 前保留旧合同快照（如复制到 `outline/contract-history/v1.json`，或至少保存临时副本），改完新合同后：

```bash
python scripts/outline_contract.py diff old-outline.json outline/outline.json --json
# 有受影响页时退出码 1；只报告不想失败时去掉 --fail-on-impact
```

脚本从 ID 增删、页序、章节、标题/表达形式变化、refs 与 trace 变化中计算影响集。例如：给页 A 插页，后面页序变了 → 对用户是重编号；给页 A 改了主结构 → 依赖它的章节页/目录/正文引用/notes 都可能受影响。**影响集是待改清单，不是自动改正文。**

固定动作（旧稿也一样，详见 `references/09` §5）：

1. 先改唯一主文件 `full-outline.md`（必要时 markdown 版 `outline.json` 同步），再改 `build_deck.py`；
2. 按 diff 影响集逐项查：目录/章扉序号 → 逐页标题（仍是结论句）→ 章节眉题/页脚 → 正文和图表里的“见第X页/图X” → 图例/跨页承接 → notes → 隐藏页/附录；
3. 若调整只是字形/坐标/留白 → 不进 diff 影响集；改代码后重渲染受影响页并复跑验证；
4. 若改的是已确认页面的「结构/文案/顺序」→ 重新生成哈希、更新 `outline.json`，让旧 `approval.json` 失配，重新向用户展示变更并取得确认后才能继续；
5. 页 ID 保持稳定可让历史对照成立；**不要重排后批量重命名旧 ID**。若确需合并两页，保留一个主 ID，另一个在 `outline/contract-history` 记 `merged_into`（如有）并在大纲修订记录说明。

## 4. 模板体检（有模板时先生成报告）

在写 tokens 前先读模板，不可直接套全篇默认：

- 检查母版/版式名称、主题字体/主题色、占位符（标题/正文/页码等）、logo、页眉页脚、必须保留页；用 `Presentation(template).slide_master` 与 `slide_layouts` 读取，必要时记录各 layout 的占位符/字号。
- 重点核对：**模板主题字体是否真实安装**（跑 `detect_ppt_env.py` 比对其 `available`）；缺字体时先用可用的近似字体并在报告中写明，不要把缺失字体名写进合同或直接代替后不提；模板是否自带页码、页脚、隐藏页等。
- 输出 `build/qa/template-report.md`：模板路径/哈希、layout 与母版清单、字体/色板、占位符、保留页、冲突和解决方案。无模板可写“无模板，采用本案 tokens”。
- **注意**：`pptx_audit.py` 对继承字号、图片/渐变/半透明底对比度是盲区；模板体检和渲染大图是它的补充，不是替代。

## 5. 生成后对账：先机检，再逐页看

生成中间文件 `build/work.pptx` 后，先跑：

```bash
python scripts/verify_outline_build.py build/work.pptx outline/outline.json \
  --out build/qa/build-verify.json --require-accessibility --json
```

它核对每页的是否存在/顺序（按 `slide.id`/契约）、标题是否出现、`required_numbers` / `required_labels` 是否进入文本、notes 是否非空、形状名是否以页 ID 为前缀、阅读顺序/alt 文本是否与合同一致，并把每个形状的 `shape_map`（order/name/kind/text_chars/alt_text_chars）记录到 JSON。**不要拿别的页的 ID 充数；它不能判断语义、视觉好坏、排版美丑。** 报告 `ok=false` 先修生成，不要进入渲染。

- 通过后 `cp build/work.pptx` 到正式交付名（或生成脚本直接输出）；正式文件仍需跑同一命令留档。可接受警告（如 alt 与合同文本略有差异、notes 未要求等）要在 `latest-report.md` 写明处理。
- 任何一轮重建/改稿都重新 `verify_outline_build.py` + render 受影响页；最终全量渲染一次。
- 页面视觉数字是否真的体现了 claim、图例、跨页衔接仍要人眼按 `references/05`/`09` 检查；机器字段不能代替内容审稿。

### 5.1 可访问性最低实现

- 每页主要文字/图像/图表/图示形状命名成 `P04.TITLE`、`P04.KPI`、`P04.CHART` 之类的稳定名；纯装饰放 `decorative`，不冒充内容。
- 有意义的图表/图片写 alt_text（结论 + 关键数据/对象），不写“图片1”；纯装饰 alt 留空。
- 用 `pptkit` 的 `set_alt_text` 或在 `add_chart(..., alt_text=...)`、`add_picture_cover(..., alt_text=...)` 时写入；合同里 `reading_order` 只列主要理解路径，不列背景装饰。
- `--require-accessibility` 让缺失 reading_order / alt 成为错误。运行 `pptx_audit.py` 做普通版式审计；可访问性合同校验由 `verify_outline_build.py` 完成。

## 6. 环境探测与渲染（macOS / Windows / Linux）

### 6.1 先探测再写 tokens

```bash
python scripts/detect_ppt_env.py --json
# 交付前/CI: python scripts/detect_ppt_env.py --strict
```

输出包含：`platform`、`ready`、`fonts.cjk` / `fonts.latin`、`available`、`libreoffice`、`rasterizer`、`pymupdf`、`pillow`、`pptx`、`warnings`。选择规则：

- 用户模板 / 品牌指定字体优先且须确认本机有该族（没有就告知并选可用的近似字体，写入 template-report）。
- 否则 `design_tokens.fonts.cjk` 用返回的 `fonts.cjk`（Windows 常为 Microsoft YaHei，macOS 常为 PingFang SC，Linux 常为 Noto Sans CJK SC），`fonts.latin` 用返回的 `fonts.latin`；不要写死一个平台字体。
- `ready=false` 或缺 LibreOffice/光栅器时：说清缺哪项，不在没有渲染的情况下说“已逐页检查”；可尝试修环境/安装依赖；不能修则如实阻塞并告知替代检查程度。

### 6.2 统一预览命令

```bash
python scripts/render_deck.py build/work.pptx --out build/renders --json
# 只重渲染改过的页: --slides 3,7-9；自定义分辨率: --dpi 150
```

脚本用一次性 LibreOffice profile 转 PDF，再由 PyMuPDF（优先）或 Poppler `pdftoppm`/`pdftocairo` 转 PNG；跨平台、自动找 `soffice`/`soffice.exe`/`libreoffice`；`--soffice` 可手动指定。输出 `renders/png/slide-NN.png`、`renders/preview.pdf`、`renders/contact-sheet.png`（可用 `--no-contact-sheet` 关）。

- 隐藏页不会出现在 LibreOffice 导出的 PDF，这是正常的；核对源 PPTX 总数/PDF 页数/可见页数。
- 如果 `render_deck.py` 报缺 LibreOffice：先安装/指定路径；**不要退回到“没渲染就交付”**。PDF/PNG 只做预览，不替代用户要的 PPTX。
- 其他平台不要照抄 `/Applications/LibreOffice.app/...` 或 `sips`。旧文档里的 macOS 命令只作历史说明，统一用本脚本。

## 7. 失败协议：修改要带失败信号，不要无限重试

生成/改稿脚本统一按下面的循环执行，**每轮只处理明确的失败项；同一失败连续 2 次没有缩小就停下报告**：

1. 运行 `python scripts/outline_contract.py validate ...`（及审批校验）；失败 → 修 md/json/hash/回执字段，不进入生成。
2. 执行生成；错误先保留旧 `build/work.pptx` 为 `build/work.prev.pptx`，不要用半成品覆盖已通过版本。
3. 对工作文件跑 `verify_outline_build.py --out build/qa/build-verify.json`；`ok=false` → 只看 `errors` 修 generator 或合同，修后重建；同一 error code 连续两轮仍在 → 停止并报告「错误项/证据/需要用户或材料决定」。
4. 运行 `render_deck.py --out build/renders --json`；渲染失败 → 检查环境/字体/LibreOffice；不把旧渲染图当新图。
5. `python scripts/pptx_audit.py ...` + 人工逐页看；对每个问题记录 `ID / 页 / 症状 / 判断 / 修法 / 重渲结果` 到 `build/qa/latest-report.md`。
6. 全部通过后更新 `build/work.pptx`、`latest-report.md`，再输出最终命名文件；任何后续编辑重新走对应步骤。

失败记录至少写：哪一步（contract / approval / build / render / audit / human）、错误代码或事实、涉及页 ID、已尝试的修复、是否阻塞及下一步。**不要把失败吞成 warning，也不要把 `ok=false` 说成通过。** 生成器要 `assert` 每个预期替换/形状名/必含项都命中，找不到就抛错。

## 8. 模板体检 + 合同 + 构建 + 渲染：一条最小链路

```bash
python scripts/detect_ppt_env.py --json > build/qa/env.json
python scripts/outline_contract.py validate outline/outline.json \
  --outline-md outline/full-outline.md --approval outline/approval.json \
  --require-approved --require-notes --require-accessibility --json
python build/build_deck.py   # 只输出 build/work.pptx，不直接覆盖正式交付
python scripts/verify_outline_build.py build/work.pptx outline/outline.json \
  --out build/qa/build-verify.json --require-accessibility --json
python scripts/render_deck.py build/work.pptx --out build/renders --json
python scripts/pptx_audit.py build/work.pptx --min-font 11 --strict-warnings --expect-notes --expect-slides N
```

`build_deck.py` 里可直接 `sys.path.insert(0, str(SKILL_DIR/'scripts'))` 后 `from pptkit import DeckKit`；使用 `outline.json` 的 tokens 和 ids 驱动生成，不要生成后再手动改名/改内容。示例见 `references/04`。
