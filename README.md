# Libero SoC Tcl Skill

一个给 **DeepSeek Harness（DSH）** 用的 skill：用 Tcl 命令行驱动 Microchip **Libero SoC** 完成
「新建工程 → 导入 HDL → 综合 → 布局布线 → 时序 → 反标 → 生成可烧录 `.pdb`」，并覆盖三段仿真、
节点锁定许可、产物自证、实验报告填写与项目整理。

## 适用环境

- Libero SoC **v11.9**（Windows），器件以 ProASIC3 / A3P060 为验证基线
- ModelSim ME 10.5c（Libero 自带）、Synplify Pro ME
- PowerShell 7 / Windows

> 命令序列以 11.9 实测为准；2023+ 版本的 `create_design`、`build_design_hierarchy`、
> `import_files -io_pdc` 等写法不同，跨版本请先对照文档。

## 安装

把本仓库放到 DSH 的用户 skill 目录：

```powershell
git clone https://github.com/<you>/libero-soc-tcl.git "$env:USERPROFILE\.dsh\skills\libero-soc-tcl"
```

或直接下载 ZIP 解压到 `%USERPROFILE%\.dsh\skills\libero-soc-tcl\`，确保该目录下有 `SKILL.md`。
重启 DSH 会话后生效。

## 内容

| 文件 | 说明 |
|---|---|
| `SKILL.md` | 主文件：13 节，从环境确认、许可、工程骨架、标准脚本、产物自证、高频坑，到报告填写与项目整理 |
| `references/flow-template.tcl` | 可复跑的全流程 Tcl 模板 |
| `references/tcl-command-map.md` | 命令速查（✅ 实测 / 📖 文档 / ❌ 该版本不可用） |
| `references/troubleshooting.md` | 报错 → 原因 → 处理 |
| `references/lab-workflow.md` | 实验类任务工作流（读文档 → 定器件 → 编码 → 构建 → 仿真 → 验收） |
| `references/74xx-designs.md` | 74HC283 / 74HC4511 实测模板与七段编码表 |
| `references/report-editing.md` | 在原 `.docx` 模板上填写报告（python-docx 锚点插入） |
| `references/project-layout.md` | 目录规范、清理规则、引脚表与波形脚本规范 |
| `references/gen_project_docs.py` | 生成器：一次产出所有工程的引脚分配表 + 三段波形脚本 |

## 已验证的关键结论

- `new_project -location` 就是工程目录本身，且必须不存在（与 GUI 语义不同）
- 11.9 的 Tcl **不能设引脚**，引脚按 Designer 自动分配；未使用的端口不会分配引脚
- 反标用 `generate_ba_files`（没有 `BACKANNOTATE` 这个 tool_name）
- 测试平台必须写 `` `timescale 1ns/1ns ``，否则 `#10` 变成 10 ps，`run` 会越过 `$finish` 反复弹框
- `.pdb` 是 zip 容器，可用 `header.xml` 自证器件与设计名；烧录走 FlashPro 的 `Load Programming File`

## 说明

示例路径（`E:\Libero_EDA`、`C:\Microsemi\Libero_SoC_v11.9`）请按自己机器修改。
本仓库仅包含方法与脚本，不包含 Libero 安装包或任何许可文件。
