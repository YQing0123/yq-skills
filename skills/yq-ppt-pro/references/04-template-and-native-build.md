# 04｜模板、原生 PPTX 生成与改稿保护

> 通用说明：以下均为原生 PPTX 生产技术，适用于任何主题。文中的“2026 年度总结”、文件名、字体与案例均只是示例；模板/品牌以当前项目 Brief 为准。

> 适用：python-pptx / OOXML 直接构建，不依赖截图式 PPT 工具。
> 核心信条：**能编辑的文本和形状优先；模板优先；用户的手改优先。**

## 0. 把 `references/02` 的表达形式落成原生对象

- **先读规格，再选对象**：并列/总分/层级/流程/泳道/状态图/时序图/循环/矩阵/图文等，用可编辑的 shapes + 文本 + 连线/connector 搭建；节点文字必须是文本框，不用截图或生图烘焙。数据图（折线、柱、条、面积、饼/环、散点、雷达等）优先用原生 chart 对象或 `python-pptx.chart`；无原生 chart 的桑基/甘特/瀑布等用原生形状+文本框绘制，每个数值与标签须能对回规格、可单独改。
- **规格 → 常量**：把当页规格里的坐标/比例/字体/字号/色值/圆角/阴影/线型/状态写进 helper 的参数或 token；不得在生成时临时换色、缩字或省掉圆角/阴影。规格没写到的默认取全篇 design tokens。
- **复杂图的简化底线**：若某种图形无法用原生对象高度还原，先简化版式/减少修饰，不得改为整页贴图；若必须用图片作参考，只比视觉不替代可编辑结构。
- **生成后验收**：渲染逐页大图对照该页的「表达形式与图示结构」规格：主结构读法、节点数、连线锚点/方向、状态/图例、字体/色值/圆角/阴影/图表轴与标签；不符合时先修，不进入交付。

## 1. 读模板：先解剖，再动笔

拿到 `.pptx` 模板后，先输出“模板体检报告”：

```python
from pptx import Presentation
from pptx.util import Emu
p = Presentation(path)
print("size", p.slide_width/914400, p.slide_height/914400, "in")   # 通常 13.333×7.5
print("slides", len(p.slides))
for i, s in enumerate(p.slides, 1):
    print(i, s.slide_layout.name, "|", s.slide_id, "|", len(s.shapes), "shapes")
    for sh in s.shapes:
        print("  ", sh.shape_type, sh.name, round(sh.left/914400,2), round(sh.top/914400,2),
              round(sh.width/914400,2), round(sh.height/914400,2),
              getattr(sh, "text", "")[:50].replace("\n"," / "))
for i, lay in enumerate(p.slide_layouts):
    print("layout", i, lay.name, [ph.placeholder_format.type for ph in lay.placeholders])
```

同时解包看 `ppt/theme/theme*.xml`（主色/字体）、`slideMaster`、`notesMaster`、`slideMasters` 的 `bg`、`ppt/slides/slideN.xml`（现有模板页 XML）。记录：

- 封面/封底是哪两页（按 layout、标题或版式命名判断）；
- 标题/副标题/日期/作者/页脚是否占位符，还是散 textbox；
- 主题色、主题字体、背景图、logo 图片（媒体文件）；
- 模板总页数、有没有母版上固定元素（logo、页脚、装饰）；
- 模板文字中是否有 `XXXX`/`XX`/`PPT模版`/`点击输入`/`Click to add` 占位文字；
- 模板的转场/动画/备注（通常没有）。

### 1.1 模板封面与封底怎么处理

先向用户确认或从原话理解：

- **严格保留模板原样**（含模板封面原有标题文字/logo/背景）：模板前/后页不动，只在中间插内容页。此时若封面标题不合身或仍是占位标题（如“XX公司 PPT模板”），提醒用户确认是否替换，但不要擅自改字。
- **保留模板视觉、替换标题**：把 `XXXX`/`PPT模版` 占位改成实际主题、副标题、姓名日期；保留公司 logo、背景、颜色、母版元素。大部分“用这个模板”指这种。
  - 对文框要同时保留原有字体字号和对齐；若替换后长度变化，优先重新断行或压缩文案，不拉长到框外。模板自身若低于 11pt，不静默照搬；在保持层级的前提下抬到可读底线。
  - 封面的日期如与现时不同（例如模板残留旧年），要更新；“2026 年度总结”等实际年份不能错。
- **只保留封底原样**：尾页模板不改。

若为“替换标题”的封面：

- 用模板原有占位符/原有文字形状（保留所有 run 的字体/色/字号与原格式）→ 替换文字后按长度调整断行/措辞；确需调字号时不得低于 11pt；
- 不要从零重新画一个封面（会丢失公司品牌/版式基因）；
- 不要把“封面标题”与“目录”放同一页。

## 2. 两种构建路线

### 路线 A：以模板为母版（默认）

```python
from pptx import Presentation
from pptx.util import Inches

prs = Presentation(template_path)
cover, ending = prs.slides[0], prs.slides[-1]   # 先记录对象/关系
# 删除模板中的样例内容页（保留 cover / ending）
sld_ids = prs.slides._sldIdLst
keep = {id(cover._element), id(ending._element)}
for sldId in list(sld_ids):
    # 通过 rId 找到对应 slide 对象，再比对
    ...
```

实际更稳的做法：

1. 先保存 `cover = prs.slides[0]`, `ending = prs.slides[-1]`（对 python-pptx 对象）；
2. 在一个 `try/finally` 中删除其他 `sldId`；或从 `prs.slides` 反向逐个删除（`prs.slides._sldIdLst.remove(...)`）。不要删除被保留的封面/封底。
3. 用空白 layout 新建内容页：

```python
blank = next(l for l in prs.slide_layouts if l.name.lower() in ("blank", "空白"))
new = prs.slides.add_slide(blank)
# 清掉空白 layout 继承来的 placeholders（不要留空框）
for ph in list(new.placeholders):
    ph._element.getparent().remove(ph._element)
```

4. 在内容页上放：先背景，后装饰，后卡片/文字；图形顺序=添加顺序；背景必须在最底。
5. 最后把封面/封底正确排序在首尾：在 `prs.slides._sldIdLst` 上重排，而不是仅在 XML 里改文件。排完后保存。

**如果模板是 3 页**：第2页很可能是内页样例/“XXXX”。不能把它留下当第2页；要么删除，要么只借 layout；最后要正好是「模板封面 + 内容页 + 模板封底」。

### 路线 B：无模板自建（或模板完全不可用）

- `Presentation()` 新建 13.333×7.5；自己生成内容页背景（浅蓝渐变/图片）与封面尾页；
- 自己画每页页眉/页脚/页码；
- 同样遵守同一 token 系统与页面规格卡；
- 把“封面/章节/内容/尾页”的区分明确：无模板版也需要有封面+目录+章节转场（除非时长很短）。

### 不建议：直接拿“别人生成的成品 pptx”当底板

另一个会话的成品/参考图可以借：

- 预生成的背景图、转场背景、尾页背景；
- 视觉配色/布局的参考（逐页参照）；
- 但**最终要按用户确认的大纲和框架重新构建**；不要顺手把别人的不同版式、不同文案结构直接当最终。

两个正常用法：

1. 把生成的 `bg_*.png` 作为当页 `add_picture` 的底层，叠加自己的原生文字/形状；
2. 用生成的“整页参考图”只看版式；最后仍用原生形状重绘。

若为了把另一个会话的 25 页“原生重绘页”搬过来：

- 先确认它是否**严格遵循本任务大纲**（页面数量、标题、每页结构）；
- 若用户说“只学样式、布局仍按我确认的来”，不得直接用其页序结构；否则就是“改了用户认可了的架构”。
- 可以复用背景图/配色/文字处理经验，不要抄其版式而破坏框架。

## 3. 原生生成 helper 规范

优先复用本 skill 的 `scripts/pptkit.py`（`DeckKit`），不要在每一案重写一套 helper：`DeckKit(prs, design_tokens)` 读取 `design_tokens.fonts`/`colors`/`font_sizes`，提供 `new_slide(page_id=...)`、`add_text`、`add_rich_text`、`add_box`、`add_card`、`add_pill`、`add_line`、`add_table`、`add_chart`、`add_picture_cover`、`set_outer_shadow`、`set_glow`、`set_alt_text`、`set_notes`、`add_slide_number` 等。`DeckKit` 的字体必须来自 `detect_ppt_env.py` 的 `fonts` 或模板体检结果，不能留空或猜。初始化示意：

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(SKILL_DIR) / "scripts"))   # SKILL_DIR = 本 yq-ppt-pro 目录
from pptx import Presentation
from pptkit import DeckKit
from pptkit import new_presentation

prs = new_presentation()                                 # 13.333 x 7.5 in 空白演示
kit = DeckKit(prs, design_tokens)                       # 来自 outline.json 的 design_tokens
slide = kit.new_slide(page_id="P04")                    # 写入稳定的 outline 页 ID
kit.add_text(slide, 0.7, 0.4, 11.5, 0.6, "结论式标题", size="page_title", color="text",
             name="P04.TITLE", bold=True)
kit.set_notes(slide, "本页口播……")
prs.save("build/work.pptx")
```

`build_deck.py` 只做本案的页面编排与 token 取值；生成后必须跑 `scripts/verify_outline_build.py`（合同）和 `scripts/render_deck.py`（渲染），再跑 `pptx_audit.py`。下面保留 helper 的原理和旧写法，**仅需扩展或维护时参考**；所有示例默认字体均必须替换为本案环境检测出的 `design_tokens.fonts.cjk`/`latin`。

### 3.1 文本

```python
def add_text(slide, x, y, w, h, text, size=12, color=BODY, bold=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=CJK_FONT,
             line_spacing=1.0, margin=0.0, name=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name or ...
    tf = tb.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(margin)
    tf.vertical_anchor = anchor
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_before = p.space_after = Pt(0)
        r = p.add_run(); r.text = line
        set_run(r, size, color, bold, font)
    return tb
```

`set_run` 需要同时写 Latin/East Asian 字体以免中文回退：

```python
def set_font(run, name, size, bold, color):
    f = run.font
    f.name = name; f.size = Pt(size); f.bold = bold
    f.color.rgb = RGBColor.from_string(color)
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = OxmlElement("a:ea"); rPr.append(ea)
    ea.set("typeface", name)
```

要点：

- 段落 `.text_frame.text = "a\nb"` 的换行会受到 python-pptx 版本影响；要么每行独立 paragraph，要么使用 `add_line_break()`；
- `word_wrap=True`，`auto_size=NONE`（不要 MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE），否则 PowerPoint 会按自己的字体度量乱改版；
- 文本框的 margin 统一为 0 或小值，才有可预测坐标；
- 一个 textbox 里不要混 3 种字号以上；需要混排时用独立 run 并逐一设字体；但复杂表格/卡片最好拆成不同文本框避免换行后偏移；
- 居中用 `PP_ALIGN.CENTER`，垂直居中 `MSO_ANCHOR.MIDDLE`。

### 3.2 形状

- 圆角矩形：`MSO_SHAPE.ROUNDED_RECTANGLE`；把 `shape.adjustments[0]` 调到 0.06–0.12；`shape.fill.solid(); shape.fill.fore_color.rgb=...`；`line.color.rgb=...; line.width=Pt(0.75)`；`shape.shadow.inherit=False`（去掉默认阴影）。
- 圆、线、箭头、多边形：`MSO_SHAPE.OVAL`、`add_connector`、`freeform`；箭头用 XML：
  `<a:tailEnd type="triangle" w="sm" len="sm"/>` 或用 `add_shape(MSO_SHAPE.RIGHT_ARROW)` 小三角。
- 半透明：

```python
fill = shape.fill; fill.solid(); fill.fore_color.rgb = RGBColor.from_string(BRAND)
from pptx.oxml.ns import qn
srgb = shape.fill.fore_color._xFill.find(qn("a:srgbClr"))
alpha = OxmlElement("a:alpha"); alpha.set("val", "20000")  # 20%
srgb.append(alpha)
```

  注：`val` 是千分之一百分数，20000=20%；太小（如 2000=2%）几乎看不见，别误当20%。

- 无边框：`shape.line.fill.background()`；`shape.shadow.inherit=False`。
- 渐变条：在 pptx 中可用 `freeform` 或半透明叠层；为了保证跨软件一致，宁可多张同色矩形叠出透明度，不依赖复杂 SVG。

### 3.3 图片、图形和 z-order

- 背景图：`pic = slide.shapes.add_picture(path, 0, 0, width=prs.slide_width, height=prs.slide_height)`，若尺寸不是 16:9 会拉伸；让它最先添加。
- 页面背景（无图片）：`slide.background.fill.solid(); fore_color.rgb=BG`。
- 后加的背景需要移到最底：`spTree.remove(pic._element); spTree.insert(2, pic._element)`（2 = 在 nvGrpSpPr/grpSpPr 之后）。不要插到 index0。
- 任何 transparent image: 在 PPT 中会显示透明 PNG alpha，可用。
- 图片裁剪：`pic.crop_left` 等；尽量在外部 prep 到合适比例。

### 3.4 表格

- 优先 native table：`tbl = slide.shapes.add_table(rows, cols, x,y,w,h).table`；用 `tbl.rows[i].height` 设置行高；超长文字的单元格会自然撑高（高度是“最小行高”），所以总高可能超过预期；用渲染验证。
- 表头填 DEEP，白字；隔行用 `F2F8FF`；边框用 `a:tcPr` XML 只留横线（`a:lnT a:lnB`）或直接无边框+水平细矩形分隔；不同软件默认表格样式差异很大，必须显式覆盖。
- 对大数据表（20+行）可考虑自己用多个文本框/矩形绘制成“伪表格”，方便精确控制行高/溢出；改字后需重测。真实数据必须原生文字可编辑。
- `tbl.first_row = True` 等样式开关会引入主题样式，可能不是你想要的深蓝；优先显式填色。

### 3.5 备注（notes）

```python
slide.notes_slide.notes_text_frame.text = "口播稿……"
```

如果导出的备注只有“单击此处添加备注”，说明没有写入。检查 `len(slide.notes_slide.notes_text_frame.text)` 应为实质内容。建议写简洁可念的 1–3 句；长讲稿可以放备注但也要精简。

### 3.6 动画/切换

- 原生 PPTX 可以加 `p:transition` 与 `p:timing`，但这是一项额外复杂度；不在用户要求时不必加，也不要为“炫”加满屏入场。
- 如用户要求：少量使用 fade / push，统一时长，不阻挡读字；用 `lxml` 写 `p:transition` 到 `sld.element`。

## 4. 重排、隐藏、删页与保存

### 4.1 重排（不改内容，只换顺序）

```python
from pptx import Presentation
prs = Presentation(src)
sldIdLst = prs.slides._sldIdLst
ids = list(sldIdLst)
# new_order 是旧序号的 0-based 列表，例如 [0,1,2,3,4,5,6,7,8,9,10,11,12,21,13,14,15,16,17,22,18,19,new_summary,20,25]
for i in ids: sldIdLst.remove(i)
for idx in new_order: sldIdLst.append(ids[idx])
prs.save(dst)
```

- **重排后必须检查上下文**：页眉章节名、标题（如“运营驱动迭代”是否属于新位置）、页脚页码、前后引导。用户提醒“A1/A2挪过去你也要重调标题”——不要只挪页。
- 挪完先渲染一次，逐页核对顺序；旧页码标签不自动变；如需从头编号要修改对应页脚 textbox 或重排编号策略。

### 4.2 隐藏备份页

```python
slide._element.set("show", "0")   # OOXML: hidden
```

注意 LibreOffice `--convert-to pdf` 默认**不导出隐藏页**！做渲染校验前要意识到：26 页中隐藏 2 页只会得 24 页 PDF。验收时要分别核对：
- 源码 26 张、展示顺序 24 张（跳过隐藏）；
- 可见页顺序与页码/目录对应；
- 隐藏页 notes 与视觉仍合法，只是不在 PDF 中；
- 不要因 PDF 页数少了就以为丢了页，也不要给隐藏页保留旧的连续页码错位。

### 4.3 删除页

删 `sldIdLst` 里对应 `<p:sldId>` 即可；注意不要删除别页；slide rels 留在包内不碍事（也可清孤儿 part，但非必须）；尽量在复制文件上操作，保留备份。

### 4.4 保存后

- `prs.save(tmp)` 后先 `zipfile.ZipFile(tmp).testzip()`；
- 再用 `Presentation(tmp)` 重开确认页数、标题、notes；
- 最后到正式输出路径（不要只留 /tmp 或只拷贝 memory 数据）；
- 记录 sha256、文件大小、页数、隐藏页数、notes 数。

## 5. 保护用户手改的版本（最重要）

一旦用户说“我手动调了格式/换了字/改了稿”，**当前磁盘上的文件成为唯一真源**：

1. 先复制备份 `original_manual_20261223.pptx`，再在副本上检查。
2. 用 diff 统计改了哪些字号/字体/颜色/文本；不要直接把旧 `build_deck.py` 重跑覆盖。
3. 修改要“最小侵袭”：只改用户点名的项/明确错误；用户为了视觉调的大字体、配色、布局如果不是错，不要全部回退到你的旧参数。
4. 字体若被用户统一放大，不要盲目缩回原模板字号；先找**溢出/孤字**，优先改文案/断行/框宽/整图重排；局部微调字号也要守住 11pt 底线，不可把用户放大的小注又压回 8–10pt。过度的全局字号归一化会破坏用户想要的视觉层级。
5. 所有改动写入工作副本→渲染→核验→另存新文件（不覆盖老版），并留下变更记录。
6. 做完给用户简短列表：修了什么（对应原编号）、哪些是用户自己做的不用改、还剩哪些待确认。

## 6. 直接编辑 OOXML 时的注意事项

- 先 `unzip -l` 确认包完整；改 XML 要保留命名空间；用 `zipfile` 写新包时保留所有 parts/rels。
- 文字在 `ppt/slides/slideN.xml` 的 `<a:t>`；一个字可能拆成多个 run。用 python-pptx 操作更好。
- 若一个段落被多个 run 拆开，**不能只用整段字符串替换**；要检查每个 run 的 `text`，或使用跨 run 的替换函数并保留原格式。常见：`['三类运行信息上报','联调','；运营版本迭代']`，替换短语只出现在第三个 run。
- 字体/颜色可能在 `<a:rPr>` 的 `latin`/`ea`/`cs` 与 `srgbClr` 中；务必同时改 `<a:ea>` 与 `<a:latin>` 的中文字体，否则 WPS/PowerPoint 会回退。
- 空的 `p:ph`/占位符要清掉，不能留在页面上显示“单击此处…”。
- 删除或重排页后要修正 `presentation.xml` 的 sldIdLst，不只是改 slide XML 文件名。

## 7. 源码组织建议

```text
build/
  build_deck.py        # 读 template，决定路线；调用每页函数
  helpers.py           # token、add_text、rect、pill、arrow、bg、notes
  page_XX_*.py         # 可选；复杂页独立
  assets/
    bg_content.png
    bg_divider.png
    bg_cover.png
    bg_end.png
    logo.png
    asset-manifest.json
  renders/
    work.pdf / png/page-XX.png / sheet1.png
  qa/
    latest-report.md
```

**命名**：生成页面函数与文件用 `page_01_cover`、`page_07_region_node`；关键 shape 名如 `t_07_title`, `c_07_right_card`，以便后续程序化定位（用户编辑后仍能找）。

> 建议先读 `scripts/pptx_audit.py` 的检查项，再把该脚本作为每次交付前最后一道机械闸。
