# Libero SoC 排错手册

每条都是真实踩过或实测确认的，按"现象 → 原因 → 处理"写。

## 工程与目录

**`Error: The 'E:/xxx' directory exists already.`**
- 原因：`new_project -location` 要求目标目录**不存在**，它把该路径直接当工程根。
- 处理：先 `file delete -force {E:/xxx}` 再建；或者把 `-location` 指到空着的新路径。

**工程建出来多套了一层目录 / 和 GUI 教程对不上**
- 原因：GUI 的 "Project location" 是**父目录**，会自动加 `<name>` 子目录；Tcl 的 `-location` **就是工程目录**。
- 处理：脚本里明确"location = 工程根"，别照 GUI 截图的填法写。

**源码被删**
- 原因：脚本开头 `file delete -force $prj` 清场时，源码如果放在工程目录里会一起没。
- 处理：源码先放 `$base/_src`，建完工程用 `file copy -force` 搬进 `hdl/`、`stimulus/` 再 `import_files`。

## 约束与引脚

**`organize_tool_files` 报 `'...pdc' is not in the project`**
- 原因：文件还没导入工程（FileManager 里没有）。
- 处理：先 `import_files -pdc {file}`，再 `organize_tool_files ...`。

**`import_files -io_pdc` 报 `Parameter 'io_pdc' is not defined. Valid command formatting is [-pdc "file"]*`**
- 原因：那是 2023+ 的写法，11.9 只有 `-pdc`。
- 处理：改用 `-pdc`。

**PDC 导入成功、编译 0 错误，但引脚没变**
- 原因：11.9 的 Tcl 编译路径**根本不读** PDC 里的 I/O 约束（验证方法：往 PDC 塞 `bogus_command_xyz 1`，编译依旧 0 错误）。
- 处理：引脚只能用 GUI（MultiView Navigator / I/O Attribute Editor）；脚本流程按"自动分配"交付，交付时把真实引脚表报给用户。别声称引脚已按教程设置。

**想 set_io 却报 invalid command**
- 原因：11.9 Tcl 没有 `set_io`（命令参考手册里检索为 0）。
- 处理：同上，GUI 操作，或接受自动分配。

## 命令与语法

**`close_project -no_save` 报 `Parameter 'no_save' is not defined`**
- 处理：只用 `close_project -save 1`；不想保存就别传参数（默认不保存行为以版本为准，稳妥做法是显式 `-save 1`）。

**`run_tool -name {BACKANNOTATE}` 无效**
- 原因：反标不是 run_tool 的 tool_name。
- 处理：用 `generate_ba_files -adb {x.adb}`。

**照抄在线文档的 `create_design` / `build_design_hierarchy` 报 invalid command**
- 原因：那是 2023.1+ 的命令。
- 处理：11.9 用 `new_project` + `import_files` + `set_root`。

## 许可

**`lmutil lmstat -a -c file` 报 `No SERVER lines in license file. (-13,66)`**
- 原因：节点锁定文件没有 SERVER 行，本来就不能当服务用。
- 处理：正常现象。用 `lmutil lmdiag -c file -n <FEATURE>` 验证；或直接让工具跑。

**怀疑许可坏了，用 ModelSim 的 vlog/vsim 测**
- 坑：Microsemi 版 ModelSim 10.5c 在无许可时 `vlog`/`vsim` 也能跑完（实测对照：故意把变量指到不存在的文件，仍然 exit 0）。
- 处理：许可真伪只信 `lmdiag` 的 "This is the correct node"，别拿 ModelSim 当探针。

**`DISK_SERIAL_NUM` 和本机对不上**
- 处理：`Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'" | Select VolumeSerialNumber`（8 位十六进制）。不一致只能重新申请许可，改文件无用。

**机器上有陌生的 lmgrd 进程**
- 说明：可能属于其他软件（例如 SolidWorks 占 25734）。与本许可无关，不要杀。

## 运行与日志

**PowerShell 里 `libero.exe` 返回 1，还附带 `NativeCommandError`**
- 原因：Tcl 脚本里有命令失败；PowerShell 把非零退出包装成异常。
- 处理：读 LOGFILE，找 `[ Line N ]` 定位；单条命令失败可用 `catch` 隔离继续。

**stderr 出现 `Qt: Untested Windows version 6.2 detected!`**
- 无害告警，忽略。

**脚本跑完窗口还开着 / 进程不退**
- 原因：缺 `exit`（或 `close_project` 抛错导致没走到 `exit`）。
- 处理：脚本末尾固定 `close_project -save 1` 然后 `exit`；用 `catch` 包住可能失败的收尾。

**日志里看不到 `=== SYNTHESIZE ===` 之类分段**
- 原因：`puts` 输出进 LOGFILE，用 `Select-String` 过滤；别只看控制台。

## 产物

**pdb 打开是乱码 / 开头不是 PK**
- 说明：pdb 是专用 zip 容器（实测 0x80 0x75 开头，`zipfile` 能正常列出 `header.xml`/`core.map`/`design.bsd`）。不要按文本打开。

**pdb 里搜不到器件名**
- 说明：字符串在加密段里搜不到；要看器件信息，读 `header.xml` 的 `extDie`/`extFam`/`inPackage`/`design`。

**时序违例报告只有 `No Path`**
- 含义：该分析方向没有违约路径，是好事，不是缺数据。没有"0 violations"字样。

**引脚和教程不一致**
- 说明：Designer 自动分配（`Fixed=No`）。若硬件接线按教程引脚，需要在 GUI 里手工锁引脚后重跑布局。

## 仿真

**`SIM_POSTSYNTH` 返回成功，但日志里只有 `Loading postsynth.xxx`，没有激励输出**
- 原因：工程没关联测试平台，`simulation/run.do` 末尾的 `run` / `log` 被注释（注释原话："no testbench is associated with the project"）。
- 处理：工程设置里把 `EntityName` 改成 tb 模块名、`TopInstanceName` 改成 DUT 实例名；或直接调 ModelSim（见命令速查表"仿真实操"）。

**`vlog-7 Failed to open design unit file ".../synthesis/<root>.v"`**
- 原因：综合后 Verilog 网表不是综合时自动产生的，只有跑过 `SIM_POSTSYNTH` 才会导出。
- 处理：先跑一次 `SIM_POSTSYNTH`，再手工仿真。

**`vsim-SDF-3250 Failed to find INSTANCE '/<root>'`**
- 原因：`-sdfmax` 的实例路径不符。Libero 自己跑时顶层就是 DUT（路径 `/<root>`）；手工仿真顶层是 testbench，实际路径是 `/<tb模块>/<DUT实例名>`。
- 处理：`-sdfmax "/tb_hc283/u_dut=...sdf"`。

**布局后仿真里输出出现多个中间值**
- 说明：不同位的路径延迟不同，逐位翻转期间出现瞬时错误码，这正是竞争冒险（毛刺）的直观证据；记录下来写进报告，不要当成仿真出错。
