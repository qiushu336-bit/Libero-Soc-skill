# 在原模板文件上填写实验报告（python-docx）

场景：老师给了一份 `.docx` 实验报告模板，要求把代码、数据、结论填进**原文件**，不能另生成一份格式不同的文档。

## 1. 备份与读取

```python
from docx import Document
import shutil

SRC = r"...\实验报告2026.docx"
shutil.copy2(SRC, SRC.replace(".docx", "_原始备份.docx"))
doc = Document(SRC)
paras = doc.paragraphs
```

## 2. 用章节范围 + 锚点定位

模板里同名文字会在多个实验里重复（例如每个实验都有"2、第一次仿真结果（截图……）"），所以先锁定章节：

```python
def idx_of(pred, start=0, end=None):
    end = len(paras) if end is None else end
    for i in range(start, end):
        if pred(paras[i].text.strip()):
            return i
    return None

i6 = idx_of(lambda t: t.startswith("实验六"))
i7 = idx_of(lambda t: t.startswith("实验七"), i6 + 1)
anchor = idx_of(lambda t: t.startswith("//74HC283代码"), i6, i7)
```

## 3. 插到锚点之后（保持顺序）

`doc.add_paragraph()` 默认追加到文末；再把它挪到锚点后面。连续插入时以上一段为新锚点：

```python
class Ins:
    def __init__(self, anchor_para):
        self.last = anchor_para._p

    def para(self, text="", size=10.5, mono=False, bold=False):
        p = doc.add_paragraph()
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.font.name = "Consolas" if mono else "宋体"
        if not mono:
            r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
        self.last.addnext(p._p)      # 关键：接到上一段之后
        self.last = p._p
        return p

    def code(self, text):
        for line in text.rstrip().splitlines():
            self.para(line if line.strip() else " ", size=8.5, mono=True)

    def table(self, rows):
        t = doc.add_table(rows=len(rows), cols=len(rows[0]))
        t.style = "Table Grid"
        for i, row in enumerate(rows):
            for j, v in enumerate(row):
                t.cell(i, j).text = str(v)
        self.last.addnext(t._tbl)
        self.last = t._tbl
```

## 4. 代码与表格的样式

- 代码：Consolas 8.5~9pt，一行一段，`space_before/after = 0`，行距 1.0；不要用文本框。
- 表格：`Table Grid`，表头加粗，字号 9pt。
- 正文：保持模板字体（宋体），并设置 `w:eastAsia` 属性，否则中文会回退成默认字体。

## 5. 截图占位

```python
p = ins.para("【截图位置 图3】74HC283 综合前仿真波形（A=0~15、B=6、含进位）", bold=True)
p.runs[0].font.color.rgb = RGBColor(0xC0, 0x00, 0x00)   # 深红醒目
```

文末再加一节"附：截图操作说明"，写清：设白底 → Zoom Full → 调窗口大小 → `Win+Shift+S` → 按 `figNN_模块_阶段.png` 命名。

## 6. 保存与常见错误

- **`PermissionError: ... .docx`**：文件正被 Word 打开。先存成 `..._已填写.docx`，提示用户关闭 Word 后覆盖；不要强杀 Word，可能丢用户未保存内容。
- 保存后抽查：`office_render` 渲染 1~3 页，确认插入位置、编号、表格没有错位；渲染时提示"字体被替代（楷体_GB2312）"属正常。
- 校验锚点数量：插入前 `assert anchor is not None`，避免静默插到文末。
