# 实验类任务工作流（课程实验 / 实验报告）

这类任务不只要"工程跑通"，还要产出报告能直接引用的数字、日志与结论。流程固定下来：

## 1. 先读实验文档

`.docx` 用 python-docx 抽段落和表格。**PowerShell 控制台会把中文显示成乱码**（GBK/UTF-8 打架），所以不要直接打印到控制台，dump 成 UTF-8 文件再用 read 工具看：

```python
import docx, io
d = docx.Document(r"C:\...\实验报告.docx")
out = io.StringIO()
for i, p in enumerate(d.paragraphs):
    if p.text.strip():
        out.write(f"[{i}] {p.style.name}: {p.text.strip()}\n")
for ti, t in enumerate(d.tables):
    out.write(f"\n=== TABLE {ti} ===\n")
    for row in t.rows:
        out.write(" | ".join(c.text.strip().replace("\n", " ") for c in row.cells) + "\n")
open(r"E:\...\report_text.txt", "w", encoding="utf-8").write(out.getvalue())
```

从文档里抓四件事：

1. **目标器件 / 封装 / 速度**：决定 `new_project` 的 `-family -die -package -speed`（例如 `ProASIC3 / A3P060 / 100 VQFP / STD`）。
2. **要做哪些模块**：实验常一次要求多颗 74 芯片，每颗一个工程。
3. **报告要什么**：几轮仿真、要不要截图、要不要上板实测——决定后面做几步。
4. **附录引脚表**（要上板才有用）：照抄下来做对照，但本 skill 的引脚策略是自动分配（SKILL §6），不据此改设计。

## 2. 规划目录

```
<base>/_src/              源码（不要放进工程目录，清场会删）
<base>/lab6/hc283/        一个芯片一个工程
<base>/lab6/hc4511/
```

## 3. 写代码（一律不写注释，见 SKILL §8）

- 组合逻辑用 `assign` / `case`；端口名对齐真值表列名，报告对照才不费劲。
- 测试平台覆盖真值表关键行 + 边界（进位、使能、非法输入），用 `$monitor` 打印时间与信号——这就是仿真证据。
- 使能/极性等语义以文档给的表为准，别默认照搬数据手册（可能不一致，见 `74xx-designs.md` 的 4511 说明）。

## 4. 建工程并构建

按 SKILL §3 的脚本，一颗芯片跑一遍，得到各自的 `.pdb`。

## 5. 仿真（三段）

见 `tcl-command-map.md` 第八节。实验报告通常要：

| 轮次 | 用什么 | 报告要回答的问题 |
|---|---|---|
| 综合前 | HDL 源码 | 功能对不对 |
| 综合后 | `synthesis/<root>.v` | 输出有没有延迟、约多少 |
| 布局后 | `<root>_ba.v` + `<root>_ba.sdf` | 延迟多少、有无竞争冒险 |

`-t 1ps` 才看得出 ns 级延迟；多位同时变化时各位在不同时刻翻转，就是竞争冒险的证据。

## 6. 验收与交付

按 SKILL §5 的验收单。交付文字里给：

- 每颗芯片的 pdb 路径 + 大小 + CHECKSUM
- 资源占用（CORE/IO 用了多少）
- 三段仿真的关键结论（延迟量级、有无毛刺）
- 引脚实际分配表
- 跳过的步骤及原因（如未上板烧录、无硬件）

## 7. 常见返工点

- 仿真日志只有 `Loading ...`，没有 `$monitor` 输出 → 测试平台没关联（`EntityName`/`TopInstanceName`）。
- `SDF ... Failed to find INSTANCE '/<root>'` → 手工仿真时路径要写成 `/<tb模块>/<DUT实例名>`。
- `synthesis/<root>.v` 不存在 → 先跑一次 `SIM_POSTSYNTH` 让它导出。
