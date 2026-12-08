# Libero SoC Tcl 命令速查表（11.9 为主）

状态标记：
- ✅ = 本机 11.9 实测通过（2026-12，A3P060 工程）
- 📖 = 仅文档记载，未在本机实测
- ❌ = 11.9 不存在或不可用（照抄新版文档会报错）

## 一、工程管理

| 命令 | 关键参数 | 说明 | 状态 |
|---|---|---|---|
| `new_project` | `-location {dir}` `-name {n}` `-family` `-die` `-package` `-speed` `-hdl` | `-location` 是工程目录本身，**必须不存在** | ✅ |
| `open_project` | `-file {x.prjx}` | 重开已有工程 | ✅ |
| `close_project` | `-save 1` | `-no_save` 非法 ❌ | ✅ |
| `import_files` | `-hdl_source {f}` / `-stimulus {f}` | 导入 HDL 与测试平台 | ✅ |
| `import_files` | `-pdc {f}` | 把 PDC 登记进 FileManager；**编译不读它** | ✅（登记成功、编译忽略） |
| `import_files` | `-io_pdc {f}` | 新版写法，11.9 报 `Parameter 'io_pdc' is not defined` | ❌ |
| `set_root` | `{module}` | 指定顶层模块 | ✅ |
| `file delete -force` / `file copy -force` | — | Tcl 原生，脚本里清场/搬源码 | ✅ |

器件参数示例：`-family {ProASIC3} -die {A3P060} -package {100 VQFP} -speed {STD}`（A3P060-VQ100）。
SmartFusion2：`-die {M2S010}`、`-package {144 VFQFPN}` 这类，包名按器件手册填。

## 二、跑流程

| 命令 | 说明 | 状态 |
|---|---|---|
| `run_tool -name {SYNTHESIZE}` | 调 Synplify Pro ME 综合 | ✅ |
| `run_tool -name {COMPILE}` | 只编译（Designer），不布局 | ✅ |
| `run_tool -name {PLACEROUTE}` | Compile + Layout 一步完成 | ✅ |
| `run_tool -name {VERIFYTIMING}` | SmartTime 时序分析 | ✅ |
| `run_tool -name {GENERATEPROGRAMMINGDATA}` | ProASIC3/Fusion 生成 `.pdb` | ✅ |
| `run_tool -name {VERIFYPOWER}` | SmartPower 功耗 | 📖 |
| `run_tool -name {SIM_PRESYNTH/SIM_POSTSYNTH/SIM_POSTLAYOUT}` | 三段仿真；前仿用 HDL，中间用 `synthesis/<root>.v`，后仿用 `designer/impl1/<root>_ba.v` + `_ba.sdf`；需工程关联 testbench | ✅ |
| `run_tool -name {GENERATEPROGRAMMINGFILE}` | 语法存在于通用表；ProASIC3 上实际用 `GENERATEPROGRAMMINGDATA` | 📖 |
| `generate_ba_files -adb {x.adb}` | 反标（生成 `.sdf`）；11.9 **没有** `BACKANNOTATE` 这个 tool_name | ✅ |

`run_tool` 支持的 tool_name 全集（11.9 手册）：
`SYNTHESIZE | COMPILE | SIM_PRESYNTH | SIM_POSTSYNTH | SIM_POSTLAYOUT | PLACEROUTE | VERIFYTIMING | VERIFYPOWER | GENERATEPROGRAMMINGFILE | GENERATE_MEMORY_MAP | PROGRAMDEVICE | CONFIGURE_CHAIN | SMARTDEBUG | SSNANALYZER | UPDATE_ENVM | UPDATE_UPROM`

可带可选参数：`-script {<工具脚本>}`、`-logfile {<日志>}`。`run_tool` 返回 0=成功、1=失败，脚本里用 `catch` 包。

## 三、约束

| 需求 | 11.9 可行做法 | 说明 |
|---|---|---|
| 时序约束 SDC | `import_files -sdc {x.sdc}` + `organize_tool_files -tool {SYNTHESIZE\|PLACEROUTE\|VERIFYTIMING} -file {x.sdc} -module {<design>::work} -input_type {constraint}` | 模块写法 `decoder2x4::work` |
| I/O 引脚约束 | **只能 GUI**（MultiView Navigator / I/O Attribute Editor） | 11.9 Tcl 无 `set_io`；PDC 可登记但编译不解析（已用假命令验证） |
| 引脚是否生效 | 看 `designer/impl1/<root>_report_pin_byname.txt` 的 `Fixed` 列 | `No` = 自动分配 |

`organize_tool_files` 的前置条件：文件必须已在工程里（否则 `'...' is not in the project`）。

## 四、Designer 原生命令（在 `designer.exe` / impl1 的 tcl 里）

Libero 跑完一项工具后会在 `designer/impl1/` 留下它自己的脚本，可直接参考：

| 命令 | 出处 | 用途 |
|---|---|---|
| `export -format "PDB" -feature "prog_fpga" {x.pdb}` | `run_designer_tool.tcl` | 直接导出 pdb |
| `report -type "pin" -listby "name" {f}` | `run_pinrpt.tcl` | 引脚报告 |
| `report -type "timing" -analysis "max" ...` | `<root>.tcl` | 时序报告 |
| `report -type "timing_violations" -slack_threshold 0.00 ...` | `<root>.tcl` | 违例报告 |

## 五、2023+/2026 新版才有的命令（11.9 不存在 ❌）

- `create_design`、`build_design_hierarchy`（改用 `new_project` + `set_root`）
- `import_files -pdc` 在新版写成 `-io_pdc`（11.9 反过来，只用 `-pdc`）
- `export_bitstream_file` / `export_prog_job`（SmartFusion2/IGLOO2 的 STP/DAT/JOB 流程）

## 六、批处理调用

```powershell
& "<LiberoRoot>\Designer\bin\libero.exe" "SCRIPT:<绝对路径>.tcl" "LOGFILE:<绝对路径>.log"
```

- 必须 `exit` 收尾，否则 GUI 常驻。
- 成败看日志关键字：`0 error(s)`、`The ... command succeeded`、`CHECKSUM:`。
- 脚本任一 Tcl 命令抛错 → 整脚本中止，日志给出行号（`[ Line N ]`）。

## 七、产物清单（`<root>`=顶层模块名）

| 文件 | 含义 |
|---|---|
| `designer/impl1/<root>.pdb` | ProASIC3/Fusion 编程数据（zip：header.xml/core.map/design.bsd/ini.xml） |
| `designer/impl1/<root>_prgdata_log.rpt` | 编程文件生成日志，含 `CHECKSUM:` |
| `designer/impl1/<root>_compile_report.txt` | 资源占用（CORE/IO/GC/…） |
| `designer/impl1/<root>_place_and_route_report.txt` | 布局布线结果 |
| `designer/impl1/<root>_report_pin_byname.txt` | 端口→引脚对照 |
| `designer/impl1/<root>_maxdelay_timingviolations_report.txt` | `No Path` 表示无违例 |
| `synthesis/<root>.edn` | 综合网表 |
| `designer/impl1/<root>.adb` | Designer 数据库（反标/改引脚都改它） |

## 八、仿真实操（11.9 实测）

两条路，都验证过。

**路 A：交给 Libero（产物规整，但要先关联 tb）**

```tcl
run_tool -name {SIM_POSTSYNTH}    ;# synthesis/<root>.v，顺便把这份网表导出
run_tool -name {SIM_POSTLAYOUT}   ;# designer/impl1/<root>_ba.v + _ba.sdf
```

前提：工程仿真设置里 `EntityName` = tb 模块名、`TopInstanceName` = DUT 实例名，与代码一致。否则 `simulation/run.do` 里 `run` 那几行会被注释掉，日志只剩 `Loading postsynth.<root>`，命令却返回成功。

**路 B：直接调 ModelSim（不依赖工程设置，实测可用）**

```powershell
$ms   = 'C:\Microsemi\Libero_SoC_v11.9\Modelsim\win32acoem'
$lib  = 'C:/Microsemi/Libero_SoC_v11.9/Designer/lib/modelsim/precompiled/vlog/proasic3'
& "$ms\vlib.exe" work
& "$ms\vmap.exe" proasic3 $lib
# 综合后：网表 + 测试平台一起编译（网表模块名与 tb 里的实例化名一致）
& "$ms\vlog.exe" -vlog01compat -work work synthesis\<root>.v  tb_<root>.v
& "$ms\vsim.exe" -c -t 1ps -L proasic3 -do "run -all; quit -f" work.tb_<root> -l sim.log
# 布局后：多给 -sdfmax，实例路径要带 tb 层
& "$ms\vlog.exe" -vlog01compat -work work designer\impl1\<root>_ba.v  tb_<root>.v
& "$ms\vsim.exe" -c -t 1ps -L proasic3 -sdfmax "/tb_<root>/u_dut=designer/impl1/<root>_ba.sdf" `
     -do "run -all; quit -f" work.tb_<root> -l sim.log
```

要点：
- `-t 1ps` 才能看出 ns 级延迟；`$monitor` 在信号每次变化时打印，输入/输出变化的**时间差就是传播延迟**。
- 布局后多位同时跳变会出现中间态（毛刺），就是竞争冒险的证据。
- `synthesis/<root>.v` 若不存在，先跑一次 `SIM_POSTSYNTH` 让它导出。
