---
name: libero-soc-tcl
description: 用 Tcl 命令行把 Microchip Libero SoC 工程从 HDL 跑到可烧录的编程文件（ProASIC3/Fusion 出 .pdb，SmartFusion2/IGLOO2 出 .stp/.job），含新建工程、导入源码、综合、布局布线、时序校验、反标、生成编程数据的完整命令序列，以及综合前/综合后/布局后三段仿真的脚本化跑法；也覆盖节点锁定（node-locked）许可的安装与校验、产物自证（checksum/header.xml/引脚报告/时序违例）、11.9 与 2023+ 的命令差异、课程实验（74 系列芯片）从读实验文档到交付的完整流程。用于用户要求"跑一遍 Libero 工程""批量自动化 Libero""生成烧录文件""装/查 Libero 许可""Libero 脚本报错排查""做课程实验/实验报告的 Libero 部分"等场景。
whenToUse: 需要以脚本方式驱动 Libero SoC（而不是手点 GUI）完成工程构建、烧录文件生成、三段仿真或课程实验时；也用于诊断 Libero 许可、工程目录、Tcl/PDC/仿真报错。仅在必须手工布引脚、交互看波形/截图时才需要 GUI。
---

# Libero SoC 自动化流程（Tcl）

目标：把「新建工程 → 导入 HDL/激励 → 综合 → 布局布线 → 时序 → 反标 → 生成编程文件」写成可重复执行的脚本，并让产物**自证有效**（不是"跑完没报错"就算过）。

## 适用与边界

- **适用**：命令行/Tcl 批跑工程构建、生成 `.pdb`（ProASIC3/Fusion）或 `.stp`/`.job`（SmartFusion2/IGLOO2）、许可安装与校验、构建结果核验。
- **不适用**：MultiView Navigator 手工布引脚、GPI 引脚规划、波形窗的交互查看/截图——这些只有 GUI 能做。仿真本身可以脚本跑（见 §3），只有"看波形、截图"要 GUI。
- **铁律**：只操作 Libero 软件与工程目录；**不改** Libero 安装目录、注册表、系统环境变量（许可变量除外，且改的是用户级）。工程文件全部落在用户指定的盘位，不动别人的工程。

## 0. 三十秒环境确认

先确认三件事再动手，否则后面全是白跑。

```powershell
# 1) 版本与安装位置
Get-Item 'C:\Microsemi\Libero_SoC_v11.9\Designer\bin\libero.exe' | Select-Object VersionInfo

# 2) 许可变量是否指向真实文件
foreach($n in 'LM_LICENSE_FILE','SNPSLMD_LICENSE_FILE','MGLS_LICENSE_FILE'){
  "$n = " + [Environment]::GetEnvironmentVariable($n,'User') + " | " + [Environment]::GetEnvironmentVariable($n,'Machine')
}

# 3) 许可对本机是否有效（唯一可靠的离线判定）
& 'C:\Microsemi\Libero_SoC_v11.9\Designer\bin\lmutil.exe' lmdiag -c 'C:\FlexLM\License.dat' -n ACTEL_BASESOC
# 期望：This is the correct node for this node-locked license
```

安装路径不是 `C:\Microsemi\Libero_SoC_v11.9` 时，改 `LIBERO_ROOT` 变量即可；`Designer\bin` 下有 `libero.exe`、`designer.exe`、`lmutil.exe`。

## 1. 许可：节点锁定（node-locked）装法

判定文件性质：含 `INCREMENT ... uncounted HOSTID=DISK_SERIAL_NUM=xxxxxxxx` 且**没有 SERVER 行** = 节点锁定，**不需要 lmgrd 许可服务**。

1. HOSTID 是**系统盘卷序列号**（8 位十六进制）。核对：

   ```powershell
   Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'" | Select-Object VolumeSerialNumber
   ```

   与许可里的 `DISK_SERIAL_NUM` 不一致 → 这份许可在本机不可能生效，只能重新申请，不要改文件。

2. 落盘到无空格路径并设只读（防工具回写）：

   ```powershell
   Copy-Item <License.dat> 'C:\FlexLM\License.dat' -Force
   Set-ItemProperty 'C:\FlexLM\License.dat' IsReadOnly $true
   ```

3. 三个引擎各认一个变量，都指向同一文件（用户级即可，无需管理员）：

   ```powershell
   foreach($k in 'LM_LICENSE_FILE','SNPSLMD_LICENSE_FILE','MGLS_LICENSE_FILE'){
     [Environment]::SetEnvironmentVariable($k,'C:\FlexLM\License.dat','User')
   }
   ```

   `LM_LICENSE_FILE`→Libero/HLS；`SNPSLMD_LICENSE_FILE`→Synplify/Synphony；`MGLS_LICENSE_FILE`→ModelSim。

4. 用 `lmdiag` 逐个 feature 校验（`ACTEL_BASESOC`、`SmartHLS`、`ACTEL_CC_BASEIP`、`actelmsimvlog`、`synplifypro_actel`…），全部出现 "correct node" 才算过。

**注意**：节点锁定文件用 `lmstat -a` 会报 `No SERVER lines in license file (-13,66)`，这是**正常**，不是故障。机器上其他厂商的 `lmgrd`（例如 SolidWorks 占用 25734 端口）与本许可无关，不要杀。

## 2. 工程骨架与目录语义（最容易踩的坑）

```tcl
new_project -location {E:/Libero_EDA/dec2x4} -name {dec2x4} \
            -family {ProASIC3} -die {A3P060} -package {100 VQFP} -speed {STD} -hdl {VERILOG}
```

- `-location` **就是工程目录本身**，而且**必须不存在**（存在会报 `The '...' directory exists already`）。
- **GUI 与 Tcl 语义不同**：GUI 的 "Project location" 是父目录，会再套一层 `<name>`；Tcl 直接把它当工程根。照 GUI 教程写脚本必踩这个坑。
- 建完会生成：`<name>.prjx`、`hdl/`、`stimulus/`、`constraint/`、`designer/impl1/`、`synthesis/`、`simulation/`、`tooldata/`。
- 器件参数写法：`-family {ProASIC3} -die {A3P060} -package {100 VQFP} -speed {STD}`（对应 A3P060-VQ100）；SmartFusion2 用 `-die {M2S010}` 之类。

源码目录被工程占用时（比如源码先放在工程目录里），先把源码挪到暂存目录，建完工程再用 Tcl 的 `file copy` 放回 `hdl/`、`stimulus/`，然后再 `import_files`。

## 3. 标准流程脚本（11.9 实测可跑）

完整模板见 `references/flow-template.tcl`，核心序列：

```tcl
set base {E:/Libero_EDA}
set prj  "$base/dec2x4"
file delete -force $prj                        ;# 重跑要干净

new_project -location $prj -name {dec2x4} -family {ProASIC3} \
            -die {A3P060} -package {100 VQFP} -speed {STD} -hdl {VERILOG}

file copy -force "$base/_src/dec2x4.v"    "$prj/hdl/dec2x4.v"
file copy -force "$base/_src/testbench.v" "$prj/stimulus/testbench.v"

import_files -hdl_source "$prj/hdl/dec2x4.v"
import_files -stimulus   "$prj/stimulus/testbench.v"
set_root {decoder2x4}

run_tool -name {SYNTHESIZE}          ;# Synplify Pro ME
run_tool -name {PLACEROUTE}          ;# Compile + Layout 一起完成
run_tool -name {VERIFYTIMING}        ;# SmartTime
generate_ba_files -adb "$prj/designer/impl1/decoder2x4.adb"   ;# 反标，生成 .sdf
run_tool -name {GENERATEPROGRAMMINGDATA}                      ;# ProASIC3 → .pdb

close_project -save 1
exit
```

`run_tool -name` 的支持值（11.9 手册）：`SYNTHESIZE | COMPILE | SIM_PRESYNTH | SIM_POSTSYNTH | SIM_POSTLAYOUT | PLACEROUTE | VERIFYTIMING | VERIFYPOWER | GENERATEPROGRAMMINGFILE | GENERATE_MEMORY_MAP | PROGRAMDEVICE | CONFIGURE_CHAIN | SMARTDEBUG | SSNANALYZER | UPDATE_ENVM | UPDATE_UPROM`。**没有 `BACKANNOTATE`**，反标用 `generate_ba_files`。

三段仿真都能用 `run_tool` 跑，但有前提（实测）：

- `SIM_POSTSYNTH` 用 `synthesis/<root>.v`（这份 Verilog 网表是它自己导出的，综合完不一定存在）；`SIM_POSTLAYOUT` 用 `designer/impl1/<root>_ba.v` + `<root>_ba.sdf`（自动生成反标文件，不必先手工反标）。
- **必须先在工程里关联测试平台**：`EntityName`（tb 模块名）与 `TopInstanceName`（DUT 实例名）要和代码一致，否则 Libero 生成的 `simulation/run.do` 会把激励注释掉——日志里只有 `Loading postsynth.<root>`，没有 `run -all`，看着"完成"其实没跑功能。
- 想绕开工程设置，可直接调 ModelSim（网表模块名与 tb 里实例化的名字一致即可），见 `references/tcl-command-map.md` 的仿真一节。

**量级参考**（A3P060 实测，用来判断仿真是否真的跑在门级/布局级）：综合后约 0~1 ns；布局后 4 位组合逻辑约 6~12 ns；多位同时变化时各位在不同时刻翻转（例如 8/10/11/12 ns 各变一位）——那是竞争冒险的正常表现，不是仿真出错。

### 3.1 多模块实验：一颗芯片一个工程

实验课常要求一次做多颗 74 系列芯片（如 74HC283 + 74HC4511）。做法是**每颗芯片独立建工程**（`<base>/lab<N>/<chip>`），共用 `<base>/_src` 放源码；各自出 pdb、各自跑三段仿真，报告里才能逐项对应"某模块的综合结果/仿真波形"。

## 4. 批处理调用与日志

```powershell
& "$root\Designer\bin\libero.exe" "SCRIPT:E:/Libero_EDA/flow.tcl" "LOGFILE:E:/Libero_EDA/flow.log"
```

- 脚本模式仍会拉起 GUI 窗口；跑完必须 `close_project` + `exit`，否则进程常驻。
- stderr 出现 `Qt: Untested Windows version 6.2 detected!` 是无害告警，不代表失败。
- 失败时 `libero.exe` 返回非 0，且 PowerShell 会附带 `NativeCommandError`；**判断成败看日志**，不看退出码。
- 日志关键行：`=== SYNTHESIZE ===` 分段、`There were 0 error(s)`、`The Generate programming file command succeeded`、`CHECKSUM:`。
- 长流程（综合+布局布线）给足超时（≥5 分钟），或放后台作业跑。

## 5. 产物定位与自证

| 产物 | 位置（`<root>` = 顶层模块名） |
|---|---|
| 编程文件 `*.pdb` | `designer/impl1/<root>.pdb` |
| 编程日志（含 CHECKSUM） | `designer/impl1/<root>_prgdata_log.rpt` |
| 综合报告 | `designer/impl1/<root>_compile_report.txt` |
| 布局布线报告 | `designer/impl1/<root>_place_and_route_report.txt` |
| 引脚报告 | `designer/impl1/<root>_report_pin_byname.txt` / `_bynumber.txt` |
| 时序违例 | `designer/impl1/<root>_maxdelay_timingviolations_report.txt`（`No Path` = 无违例） |
| 反标网表 | `designer/impl1/<root>_ba.v` 与 `<root>_ba.sdf`（布局后仿真用） |
| 仿真脚本与日志 | `simulation/run.do`、`simulation/testbench_postsynth_simulation.log` / `..._postlayout_...log` |

`.pdb` 是个 zip 容器（`header.xml`、`core.map`、`design.bsd`、`ini.xml`、`depends.txt`），**未加密**，可直接解包核验器件与设计名：

```python
import zipfile
z = zipfile.ZipFile(r"E:\Libero_EDA\dec2x4\designer\impl1\decoder2x4.pdb")
h = z.read("header.xml").decode("utf-8", "ignore")
assert "A3P060" in h and "decoder2x4" in h   # extDie / design
```

**烧录入口**：`.pdb` 是**编程数据文件**，不是 FlashPro 工程。两条路：Libero 的 Design Flow → Program Device（自动拉起 FlashPro 并带好 pdb）；或 FlashPro → **New Project**（选 ProASIC3/A3P060、Single device）→ **Configure Device** → 选 `designer/impl1/<root>.pdb` → RUN。FlashPro 的 **Open Project** 打开的是它自己 `New Project` 建出的工程，不是你生成的这个 pdb。

交付前跑这张验收单，任一项不过就不要说"成功了"：

- [ ] 综合报告 `0 error(s)`，资源占用合理（CORE/IO 都 < 100%）
- [ ] 布局布线报告 succeeded，日志无 `ERROR`
- [ ] 时序违例报告为 `No Path`
- [ ] 编程日志有 `Wrote to the file` + `CHECKSUM`
- [ ] `header.xml` 的 `extDie`/`inPackage`/`design` 与目标器件、工程名一致
- [ ] 引脚报告已读出（自动分配，按实际值交付，不对齐教程）

## 6. 高频坑（详版见 `references/troubleshooting.md`）

1. `new_project` 报目录已存在 → `-location` 必须是新目录；先 `file delete -force`。
2. **引脚一律采用 Designer 自动分配**（已定为默认策略，不再尝试对齐教程或实验箱引脚表，也不为引脚去动 GUI）。交付时把 `_report_pin_byname.txt` 里的真实引脚表报出来即可；用户若明确要求锁引脚，再走 GUI 的 MultiView Navigator，并先告知这是唯一途径。
3. **别照抄 2023+ 在线文档**：`create_design`、`build_design_hierarchy`、`import_files -io_pdc` 在 11.9 里不存在；11.9 用 `new_project` + `set_root`，PDC 参数是 `-pdc`。
4. `close_project -no_save` 非法；用 `close_project -save 1`。
5. 许可是否真的可用，只信 `lmdiag`；Microsemi 版 ModelSim 的 `vlog/vsim` 在无许可时也可能跑起来，拿它当"许可测试"会误判。
6. 节点锁定文件 `lmstat` 必然报 `No SERVER lines`，别去架服务。
7. 手工改 `.prjx` 或工程内文件容易把工程弄坏；要改就重跑脚本。
8. 仿真日志"Simulation completed"不等于跑了激励：先看日志有没有 `run -all` 和 `$monitor` 输出，没有就是测试平台没关联上（`EntityName`/`TopInstanceName`）。
9. 布局后仿真 SDF 报 `Failed to find INSTANCE '/<root>'`：顶层是 testbench 时，`-sdfmax` 的实例路径要写成 `/<tb模块>/<DUT实例名>`。
10. **测试平台必须写 `` `timescale 1ns/1ns ``**。不写时 ModelSim 按 `-t 1ps` 把 `#10` 当成 10 **ps**，整个仿真只有几百 ps；此时 `run 155ns` 会瞬间跑过 `$finish`，于是**反复弹出 "Finish Vsim" 或进程直接退出**，看起来像"仿真莫名结束"。加上 timescale 后 `#10` 才是 10 ns。另外 `run` 的时长要**短于 tb 的结束时刻**（如 tb 在 180 ns `$finish`，就 `run 175ns`），否则同样会弹框。
11. **`$width` 报错是 I/O 模型对毛刺的脉冲宽度告警**（如 `$width( negedge D:162933 ps, ...)`），是竞争冒险的体现，不停止仿真、不影响波形；报告里当"竞争冒险证据"记录，不要当成代码错误。
12. **自动分配的引脚文档放在每个项目根目录**：`引脚分配表.txt`，内容为 端口→引脚→I/O 单元 表 + 说明（Fixed=No、需 MultiView 手工锁定才与实验箱一致）。
13. **没被用到的端口不会分配引脚**：Synplify 会报 `Input R1 is unused.`，该端口在网表里只剩声明、没有 I/O buffer，引脚表自然查不到。要保留就把它真正写进逻辑（例如对全部输入写 16 项 `case` 直译真值表），否则不要当成漏配。

## 7. 版本与文档

- 本机 11.9 自带手册：`<LiberoRoot>\Designer\doc\libero_soc_tcl_cmd_ref_ug.pdf`（封面标 v11.8 SP4，2018 版）。
- 官方下载（2021 修订，内容更新）：`https://ww1.microchip.com/downloads/aemdocuments/documents/fpga/core-docs/libero/11_8_4/tool/libero_soc_tcl_cmd_ref_ug.pdf`
- 在线最新帮助（2023.1/2026.1，命令名有变化，仅作参考）：`https://onlinedocs.microchip.com/oxy/GUID-AFCB5DCC-964F-4BE7-AA46-C756FA87ED7B-en-US-22/GUID-57F343EE-367D-49E7-B054-3EB4B9C3F464.html`
- 命令速查：`references/tcl-command-map.md`（含实测状态标注 ✅/📖）。
- 实验类任务的工作流（读文档 → 取器件/要求 → 规划工程 → 编码 → 构建 → 验收）：`references/lab-workflow.md`。
- 已实测的 74 系列设计模板与七段编码表：`references/74xx-designs.md`。
- 在原模板 `.docx` 上填写报告（python-docx 锚点插入、代码/表格样式、文件被占用的处理）：`references/report-editing.md`。
- 项目整理、引脚分配表、波形脚本的规范与生成器：`references/project-layout.md`、`references/gen_project_docs.py`。

## 8. 代码约定

**代码一律不写注释。** 生成的 HDL、测试平台、约束文件里不出现 `//`、`/* */`、`#` 说明文字，也不写行尾注释；要解释设计意图就写在交付说明或报告文字里，不写进代码。这条对所有生成的源码生效，除非用户当次明确要求加注释。

## 9. 截图

**agent 不能替用户截图。** ModelSim 的缩放、白底靠脚本驱动不可靠（`wave zoom full` 常不生效），不要为此反复试 GUI。做法：按文档要求留 `【截图位置 图N】说明` 占位，并告诉用户操作步骤（打开波形 → 设白底 → Zoom Full → `Win+Shift+S`）。

**把"打开波形"做成项目内的一键脚本**：每个工程目录放 `wave_1_pre.bat`、`wave_2_syn.bat`、`wave_3_pl.bat`（同名 `.do` 里写 `vmap/vlib/vlog/vsim/add wave/run`），内容分别对应综合前 HDL、综合后 `synthesis/<root>.v`、布局后 `<root>_ba.v` + SDF。`.bat` 只做 `cd /d "%~dp0"` 再 `start` 调 `modelsim.exe -do "do <项目>/wave_x.do"`，用户双击即可看到波形。

## 10. 交付时怎么说

- 给绝对路径 + 大小 + checksum + 器件核验结论，而不是"已生成"。
- 明确列出**跳过的可选步骤**（仿真、手工引脚）及其原因。
- 交付后说明下一步可复跑：把脚本路径一并给出。
- 实验类任务额外给一张"端口 → 实验箱子箱物理引脚"的对应表（附录有表就照抄）；引脚按自动分配处理，只报实际值、不对齐教程。

## 11. 换机与移植

**skill 里只有方法，不带环境。** 目录内容是 `SKILL.md` + `references/`（4 个 md + 1 个 Tcl 模板），**不含** Libero 安装包、许可文件、工程、HDL 源码或 pdb；也不要指望把 `E:\Libero_EDA` 下的产物一起拷过去就能跑。

换机器需要：

1. **同版本 Libero**。本 skill 的命令序列以 11.9 为验证基线；2023+/2026 的 `create_design`、`build_design_hierarchy`、`import_files -io_pdc` 等写法不同（见 §6 第 3 条、§7），跨版本先核对命令再照搬。
2. **重新申请许可**。节点锁定绑定的是本机系统盘卷序列号，skill 无法携带许可；新机器先 `Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"` 对序列号，再按 §1 落盘、设 3 个用户级变量、用 `lmdiag` 验证。
3. **改三处路径**：`libero.exe` 安装路径（§0/§4 的命令行）、license 文件路径（§1）、工程根盘位（`flow-template.tcl` 顶部的 `base`）。
4. **随附工具**：ModelSim ME / Synplify Pro 由 Libero 安装包自带；真正烧录还要 FlashPro（单独安装 + 烧录器），本 skill 不覆盖烧录。
5. **不要管理员权限**：环境变量用用户级即可。

移植后自检：§0 三件事 → 用 `flow-template.tcl` 跑一个最小工程 → §5 验收单全过，才算这台机器可用。

平台限制：本 skill 按 Windows + PowerShell 写（`libero.exe`、`Get-CimInstance`、盘符路径）；Linux 下可执行文件与命令写法不同，未实测。

## 12. 实验报告：在原文件上填

1. 先备份原 `.docx`，用 python-docx 打开**原文件**，按锚点插入（`anchor._p.addnext(new._p)`），保持原有格式，不新建文档。
2. 同名锚点会跨实验重复（如每个实验都有"2、第一次仿真结果"），先锁定章节范围再定位。
3. 文件被 Word 占用会 `PermissionError`：存成 `_已填写.docx` 让用户替换，不要强杀 Word。
4. **只按题目要求填**：如附加题只要求"真值表、代码、三次仿真截图、RTL 图"，就不要加综合资源表、引脚表、延迟分析等无关内容。
5. 细节见 `references/report-editing.md`。

## 13. 项目整理与交付物

每个工程收口后只保留三样"门面"内容，其余中间产物全删：

```
<base>\_src\            源码（各工程共用）
<base>\lab<N>\<chip>\   每颗芯片一个工程
   ├─ hdl\ stimulus\ synthesis\ designer\     ← Libero 自己的目录，保留
   ├─ 引脚分配表.txt                          ← 交付物 1
   └─ wave_1_pre / 2_syn / 3_pl .bat + .do     ← 交付物 2
```

- **清理**：删 `sim_*`、`vcd_*`、`lg_*`、`shots`、`_check`、一次性 `*.tcl`/`*.log`。十几 MB 的目录通常能压到 2~3 MB；`hdl/`、`stimulus/`、`synthesis/`、`designer/`、`.prjx`、`.pdb`、`*_ba.v`、`*_ba.sdf` 不能删。
- **引脚分配表.txt**：从 `designer/impl1/<root>_report_pin_byname.txt` 生成，含器件/封装/生成时间、`端口|引脚|I/O 单元`三列、以及"固定=No、需 MVN 手工锁定"的说明；**未分配引脚的端口要单独解释**（Synplify 报 `Input X is unused.`，属综合优化，不是漏配）。
- **波形脚本**：三段 `.bat` + `.do`，`.bat` 只做 `cd /d "%~dp0"` 再 `start modelsim.exe -do "do <绝对路径>.do"`；`.do` 依次 `vmap proasic3 / vlib work / vlog / vsim / add wave / run`。三段分别对应 `hdl/<root>.v`、`synthesis/<root>.v`、`<root>_ba.v + -sdfmax`。
- **两条硬约束**：测试平台必须有 `` `timescale 1ns/1ns ``；`run` 时长必须短于 tb 的 `$finish` 时刻。
- 生成器：`references/gen_project_docs.py`（改 `PROJECTS` 配置后直接跑，一次生成全部工程的引脚表和波形脚本）；规范细节见 `references/project-layout.md`。
