# 05｜渲染、比对、精修与交付

> 通用说明：以下质检/修复/交付规则适用于任何主题的 PPT。文中出现的“年度”“2027”“案例文件名”来自年度总结案例，只用于示范问题类型与修法。

> 原则：**先渲染再判断，先看大图再下结论，修完再全量渲染。**
> “代码生成了 PPTX”只算完成一半；另一半是逐页看成品。

## 1. 渲染管线

### 1.1 LibreOffice → PDF → PNG（只做预览）

```bash
SOFFICE="/Applications/LibreOffice.app/Contents/MacOS/soffice"
mkdir -p build/renders/png
"$SOFFICE" --headless -env:UserInstallation=file:///tmp/lo_profile_yq \
  --convert-to pdf --outdir build/renders build/work.pptx
# 输出文件名为 build/renders/work.pdf

python3 - <<'PY'
import pypdf
r = pypdf.PdfReader("build/renders/work.pdf")
print("PDF pages", len(r.pages))
for i, pg in enumerate(r.pages, 1):
    w = pypdf.PdfWriter(); w.add_page(pg)
    w.write(f"build/renders/pages-{i:02d}.pdf")
PY
for f in build/renders/pages-*.pdf; do
  n=$(basename "$f" .pdf)
  sips -s format png -Z 1600 "$f" --out "build/renders/png/${n#pages-}.png" >/dev/null
done
```

- macOS 无 pdftoppm 时 `sips` 可用；不要把 PDF 交付（除非用户要）。
- 渲染前删掉旧输出/用独立 profile；避免 LibreOffice 的“已存在打开文档/文件锁”导致读到旧图。若 soffice 报用户配置错，换一个临时 profile 重试，别直接断定失败。
- **隐藏页不会被 LibreOffice 导出**：请单独核对“源 PPTX 总数 vs PDF 页数 vs 可见页数”三者关系；把隐藏页保留在 PPTX，不要求它出现在预览 PDF。
- 用 PIL 拼 4×3 缩略总览用于扫全篇节奏；**逐页大图**（1600×900 或 1200×675）用于读字、查溢出。
- 如果用户只给成品 PDF/截图/图片：无需转 PDF，直接看；只交付要求格式。

### 1.2 保存渲染 QA 记录

`build/qa/latest-report.md`：

```text
迭代：v3
文件：build/work.pptx (sha256:...，大小)
源页数/隐藏/可见/PDF页数：26/2/24/24
字体家族：Microsoft YaHei
字号分布：{11:..., 12:..., 14:..., 28:..., 40:..., ...}；最小显式字号：11pt；<11pt：0
发现：
FIXED-01 P05 泳道第一个节点拆成两行；无溢出
OPEN-02 ...
结论：...（可交付/需再改）
```

## 2. 第一轮：结构/内容审查

先不看颜色，做“不看设计只读事实”的审查：

- [ ] 页序是否连续；目录/页眉章节/页脚页码/标题层级是否一致。
- [ ] 每页标题是否还与内容一致（粘页、删页、换章节后尤其容易错）。
- [ ] 数字口径、单位、时点、对比对象；同一个图/表中是否混时点。
- [ ] 是否出现“初验→终验”“适配→认证”“方案→上线”式越级；与 `research/redlines.md` 对照。
- [ ] 正文有没有“证据/口径/来源：某报告/某编号/代码提交/接口数”等自证或技术清单（除非技术评审场合/附录）。
- [ ] 重复句/重复标题/模板占位文字（`XXXX`、`PPT模版`、`单击此处`）是否清干净。
- [ ] 术语一致性：同一产品用同一个名字；一页内不要同时出现三个版本的同义简称。
- [ ] **读者视角通读**：只读目录与逐页标题，能否组成“问题→路线→结论”；逐页写一句“读者此刻的疑问 / 这页回答了什么”，没有独立任务的页合并、下沉备用或删掉；同一数字、结论、问题不在多页逐字重复。方法见 `09-reader-review-and-visual-preflight.md`。

## 3. 第二轮：版式逐页 checklist

看 1600px 大图，逐页过：

- **溢出**：文字超出卡片/色块/页面；最后一行掉到色带外；表格底部顶到脚注。
- **孤字**：一行仅 1–2 字（如“代”“式”“试用”“对账”“对接。”）；先改文案/删虚词/换行或重排；不得靠把字缩到 11pt 以下解决。
- **重叠**：标题压图/压副标题、卡片文字压边、页码/页眉被 logo 遮、图标盖字。
- **对齐**：同排卡片顶线/底线/内边距一致；箭头在节点中线；文本基线/左界一致。
- **流程/箭头**：箭头贴框但不过线；图例解释状态；虚实线对比够。
- **颜色**：语义色统一（绿=已具备/完成；橙=待补/在研）；浅底上的白字低对比必须改（用蓝字/深字/深底）。
- **字号**：所有可见文字（正文、表格、图例、图表标签、脚注、页眉页脚）显式字号 ≥11pt；同层级同字号；同页卡片标题不能有的 20 有的 16；正文/标题/小注形成清楚层级，不靠缩小字号塞内容。
- **留白与密度**：安全边距、卡片内边距、行距一致；一页拥挤、边距消失或全文一种字号时，先删句/并句/拆页/重排，不靠压字号。
- **对比**：小号灰字在白/浅蓝底可读；正常文字对比度建议 ≥4.5:1，大字/大字数字 ≥3:1；低对比必须改字色、底色或字重。
- **图示**：节点轴、箭头、分组、标签是否仍服务当前结论；同图可解则只改字，节点/层级/关系表达变了就重排整图，不要用旧图硬塞新内容。
- **页码**：改页序/删页/插页后，自动 slide number field 会随页更新；无法自动或用户不要时，全篇取消页码，不留手写 `xx/yy`。
- **视觉重心**：第一焦点是标题/关键数字，不是无关装饰。
- **图片**：背景图/motif 不盖内容；不拉伸变形；logo 清晰；无生成乱码。

### 3.1 自动捕“孤字”

```python
import pypdf, re
r = pypdf.PdfReader(pdf)
for i, pg in enumerate(r.pages, 1):
    text = pg.extract_text(extraction_mode="layout")
    for ln in text.splitlines():
        s = ln.strip()
        c = re.sub(r"\s+", "", s)
        # 候选：1-5 字；人工排除竖向表头/序号/页码/正常短标签
        if 1 <= len(c) <= 5:
            print(i, repr(s))
```

注意假阳性：页眉/页脚、`01/04`、`全年总览`、章节大字、左侧竖排标签、表头小标签都属正常。**凡是句子尾行只剩 1–3 字的，就是需要改的候选**。

### 3.2 溢出/越界的机械探测

- `python-pptx` 遍历所有 shapes：`left < 0`、`top <0`、`left+width>slide_width` 等（容忍1-2px）；排除故意出血的背景图。
- 对同页相同类型卡片的 `width/top/height` 做聚类，看差 >0.05in 的异常；对表格行高 + 内容估算。
- 把每页渲染 PNG 做“边距信封”：检查文字/形状是否离页边 <0.2in 或压页脚；视觉检查仍必需。
- `pptx_audit.py` 已提供基础实现，可直接运行并二次人工核验。

## 4. 第三轮：全篇 token 一致/字号归一

### 4.1 统计

```python
from pptx import Presentation
from collections import Counter
p = Presentation(path)
sizes = Counter(); fonts = Counter(); colors = Counter()
for s in p.slides:
    for sh in s.shapes:
        if not sh.has_text_frame: continue
        for para in sh.text_frame.paragraphs:
            for r in para.runs:
                if r.font.size: sizes[round(r.font.size.pt,1)] += 1
                if r.font.name: fonts[r.font.name] += 1
                try: colors[str(r.font.color.rgb)] += 1
                except Exception: pass
print(len(sizes), sorted(sizes.items()))
```

常见问题：手动调整后出现 `64.5/43.1/41.5/47/226/184/212/204` 等“每个同类章节都不同”的字号；同一页正文 10/11/12/14 乱用；表格中 8/9/10 混。  
方法：

1. 先把语义角色列出来：页标题/副标题/卡片标题/正文/小字/表头/表格/脚注/页眉页脚/展示大数字/章节大汉字/章节标题/章节副标/章节标签/封面。
2. 每角色定 1 个字号（允许±0.5pt 的无感差异；不要 44 vs 47 混用）。
3. 对全篇 run 做**分级映射**（按字号区间落到目标阶梯），仅排除“独立展示型大数字”：`if size>=32 and is_display_number: keep`；否则 round to stack。
4. 例外白名单：卡片编号、KPI 大数字等专属显示字号，可独立但同类的值一致。
5. 颜色同理：地图类语义色用 tokens；墨色用 BODY/DEEP/MUTED，不要每个页都新取一个灰。
6. 改完重新统计次数并渲染；记录 `before -> after`。

> **不要过度归一**：手动排版如果已经把正文放大到 14（用户喜欢的可读性）就不要退回 11；但所有“正文”都应是14。用户的 14 宽版 + 12 常规 + 11 密集 是合理三档；显示大数字的 54 和正文 14 不冲突。

## 5. 第四轮：逐页修——常见问题与修法

| 症状 | 优先修法 | 不要做 |
|---|---|---|
| 一段文字只剩1–2字垂到下一行 | 删虚词（“版本”“的”“类”）；换同义短词（“一线反馈”→“一线声音”）；缩短时只删 0.5pt 是最后手段 | 直接把整页字号全缩一圈，破坏层级 |
| 泳道时间点文字折3行掉到卡外 | 把事件改成更短的两行短语，必要时加换行；调槽宽或重画泳道；保持同行其他节点字号不变 | 把字号降到 11pt 以下 / 改格子/拉高整页导致下方溢出 |
| 底部横条文字折行 | 精简短句，去掉与主标题重复的信息 | 在横条外漏字 |
| 章节长标题折成两行贴副标题 | 章节主标题 44pt（长可 42）；合理断句（在逗号后换）；保持副标题间距 ≥0.18in | 只缩副标题造成主次颠倒 |
| 标题或页码压到文字 | 缩短标题、减1–2pt、重新断句，必要时移动装饰 | 缩小下边全部内容
| 同一句出现两次 | 删除重复的孤立字框；保留一个在最佳位置 | 两个都调不同字号（会像编辑遗漏）
| 图文/表内跨 run 的短语替换失败 | 打印 paragraph.runs；对包含该短语的 run 做子串替换，或重建该段并保留样式 | 只看 `.text` 就以为替换成功
| 编号/口径占位：想写内部代号 | 面向业务听众改成文件全称《××方案》；内部表里才保留代码 | 满屏内部代号让听众猜
| 预览已包含信息重复（如未上线） | 若「进度50%」已表达未完成，就不必重复“未上线”；按用户口径删冗余 | 为“精确”加更多嵌套括号

### 5.1 修改脚本的模式

在副本上操作，断言每个替换文本都命中（**没命中就要报错**，不能静默通过）：

```python
def replace_in_slide(slide, old, new):
    hit = 0
    for sh in slide.shapes:
        if not sh.has_text_frame: continue
        for p in sh.text_frame.paragraphs:
            # 1) 整段命中：保留首 run 样式
            if old in p.text:
                for r in p.runs[1:]:
                    r._r.getparent().remove(r._r)
                if p.runs:
                    p.runs[0].text = p.text.replace(old, new)
                    hit += 1
            # 2) 单 run 子串命中
            else:
                for r in p.runs:
                    if old in r.text:
                        r.text = r.text.replace(old, new); hit += 1
    return hit
```

（上面的 `p.text`/`p.runs[0].text` 顺序在替换前要先抓取，以免改完读回旧/新值；复杂多 run 可更稳用单 run 子串法或逐字符索引。总之 **assert hit>0**。）

## 6. 终检与交付

### 6.1 交付前最后 10 分钟

- `python scripts/pptx_audit.py <final.pptx> --min-font 11 --strict-warnings --expect-notes --expect-slides N` （检查 zip 可解/页数/隐藏/notes/字号底线与层级/留白密度/对比/手写页码/越界/重复文本）
- 打开（或重读）最终文件：`Presentation(final)` 页数=预期；notes 数=每页有内容（26/26）。
- 对比修改前备份：`md5`/`sha256` 记录；原始不改。
- 全量渲染 final 一次：总览 + 关键大图；不要只测了局部页。
- 目录/页签：若文件重排过，重新数 slides 的 display order；hidden slides 不出现在 PDF 是正常。
- 文件命名：
  `{{姓名}}_{{年度}}{{主题}}_原生精修版.pptx`
  （项目_主题_版本_日期_变更说明；避免 `final_final_v2`）
- 清理：工作路径、`/tmp` 预览不交付；只把最终 pptx 告诉用户/链接。
- 如用户只要 PPTX，最终答复不要提 PDF/Word/MD 等多余物；可提“已通过逐页渲染核验”。

### 6.2 交付说明模板

```
已更新：<文件链接>
本轮只改你点名的项：1 ...；2 ...；...
未动：你手动调整的字体/配色层级（除必要一致化）/封面/封底。
核验：26页，2页隐藏备用；PDF预览24页（隐藏页不导出）；全部notes存在；无溢出/孤字...
```

## 7. 本轮会话的真实经验（可直接当 checklist）

- 用户通篇手动放大字号后：不要抱怨；先统计字号 -> 发现 83 种；归类到 35 种（含展示型），不是盲目压回原字号。
- 字体放大后曾出现标签文字变浅、白底发虚：纯色文字+纯色底的对比现在可由 `pptx_audit.py` 的 `contrast_review_runs` / `low_contrast_runs` 预警；图片、渐变与半透明底仍只能靠渲染大图人工发现。脚本通过不等于所有背景都能算清。
- 第4页的标签白字/浅底是后来重绘时按参考 P04 调成深蓝大字的，**之后不要因某个自动归一又把大字颜色改回亮蓝**。
- 一位同事/另一会话生成的“参考图版”可以拿来校对风格与背景；但用户明确说“架构和大纲按已确认框架，参考只学样式”，所以不能整包换方案。
- 改了背景图后所有页/版式参考更新，要重新全量渲染；不要只验改动页。
- 用户让“将 A1/A2 移到正文后”时，移动了还要逐页重新读上下文，重调标题、章眉、页码；不能只 phy 换顺序。
- 用户删了你认为要留的字/内容，只要不造成误导，就按用户来；下次别再擅自加回去。
