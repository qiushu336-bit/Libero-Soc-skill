# 项目整理与交付物规范

做完一个 Libero 实验/项目后，目录往往会堆满仿真临时目录、VCD、日志。按下面的约定收口，交付时一眼就能看懂。

## 1. 目录约定

```
<base>\                         例：E:\Libero_EDA
├─ _src\                        源码（.v / .vhd + 测试平台），各工程共用一份
├─ lab<N>\<chip>\               每颗芯片一个工程（lab6\hc283、lab6\hc4511、lab6\elevator）
│  ├─ hdl\                      设计源码
│  ├─ stimulus\                 测试平台
│  ├─ synthesis\                .edn、Synplify 报告、导出的 <root>.v
│  ├─ designer\impl1\           .adb、.pdb、<root>_ba.v/_ba.sdf、各类 report
│  ├─ 引脚分配表.txt            ← 交付物
│  └─ wave_1_pre / 2_syn / 3_pl .bat + .do   ← 交付物
└─ <其它独立工程>\              如实验2 的 dec2x4
```

原则：
- **一个芯片一个工程**，共用 `_src` 的源码副本；工程目录别嵌套太深。
- 工程内只保留 Libero 自己生成的目录，不往里面塞笔记、截图、临时脚本。
- 交付物（引脚表、波形脚本）放在**每个工程的根目录**，双击/双击即可用。

## 2. 清理规则

删除这些（都是可再生的中间产物）：

```powershell
$b='E:\Libero_EDA'
Get-ChildItem "$b\lab6" -Directory | Where-Object { $_.Name -notin 'hc283','hc4511','elevator' } |
    Remove-Item -Recurse -Force
Remove-Item "$b\lab6\*.py","$b\*.tcl","$b\*.log" -Force
```

典型可删：`sim_*`、`vcd_*`、`lg_*`（vlog/vsim 临时工作库）、`shots`、`screenshots`、`_check`、一次性 `build_*.tcl` / `*.log`。
一个学期的实验做下来，清理后通常从十几 MB 降到 2~3 MB。

**别删**：`hdl/`、`stimulus/`、`synthesis/`、`designer/`、`.prjx`、`.pdb`、`*_ba.v`、`*_ba.sdf`、引脚报告、综合/布局报告。

## 3. 每个项目必须有的两个交付物

### 3.1 引脚分配表.txt

从 `designer/impl1/<root>_report_pin_byname.txt` 解析生成，必须包含：

- 设计名、器件系列、芯片型号、封装、引脚来源（自动分配 Fixed=No）、生成时间；
- 三列表：端口 / 引脚 / I/O 单元；
- 尾部说明：自动分配、未手工锁定；要按实验箱接线需 MultiView Navigator 手工锁定；
- **未出现在表中的端口要单独解释**：Synplify 常报 `Input R1 is unused.`，该端口被综合优化、没有 I/O buffer，不是漏配。若实验要求保留，应把该输入真正写进逻辑（例如 16 项 `case` 直译真值表）后重新综合。

生成器见 `gen_project_docs.py` 的 `write_pin_doc()`。

### 3.2 波形脚本（三段）

每个工程根目录放三组 `.bat` + `.do`，双击即打开 ModelSim 并显示对应阶段的波形：

| 文件 | 阶段 | 网表 |
|---|---|---|
| `wave_1_pre.bat/.do` | 综合前 | `hdl/<root>.v` |
| `wave_2_syn.bat/.do` | 综合后 | `synthesis/<root>.v` |
| `wave_3_pl.bat/.do` | 布局后 | `designer/impl1/<root>_ba.v` + `-sdfmax` |

`.bat` 只做两件事：

```bat
@echo off
cd /d "%~dp0"
start "" "C:\Microsemi\Libero_SoC_v11.9\Modelsim\win32acoem\modelsim.exe" -do "do E:/.../<proj>/wave_1_pre.do"
```

`.do` 内容：

```tcl
vmap proasic3 {C:/Microsemi/Libero_SoC_v11.9/Designer/lib/modelsim/precompiled/vlog/proasic3}
vlib work
vlog -vlog01compat -work work {E:/.../hdl/<root>.v} {E:/.../stimulus/<tb>.v}
vsim -t 1ps -L proasic3 work.<tb>
add wave -radix binary /<tb>/R4
add wave -radix binary /<tb>/L
run 155ns
```

生成器见 `gen_project_docs.py` 的 `write_wave_scripts()`。

## 4. 三条硬性约束（否则用户会踩坑）

1. **测试平台必须写 `` `timescale 1ns/1ns ``**。不写时 `-t 1ps` 会把 `#10` 当 10 ps，仿真只有几百 ps，`run 155ns` 瞬间越过 `$finish` → 反复弹 "Finish Vsim"。
2. **`run` 时长必须短于 tb 结束时刻**：tb 在 180 ns `$finish`，就 `run 175ns`。宁可少跑几纳秒，也不要踩线。
3. **布局后必须带 `-sdfmax /<tb>/<实例>=<root>_ba.sdf`**，否则没有延迟，看不出竞争冒险。

## 5. 验证方式

- 引脚表：端口数与 `_report_pin_byname.txt` 行数一致；缺失端口必须有解释。
- 波形脚本：先用 `vlog` 把三步的网表+tb 都编一遍（9 个组合 0 error），再用 `vsim -c -do "run <时长>; quit -f"` 检查日志中**没有** `$finish`、且 `$monitor` 有输出。
- 脚本路径全部用绝对路径，避免用户从别的目录双击时找不到文件。
