# Libero SoC 全流程模板（11.9 实测通过）
# 用法：
#   & "<LiberoRoot>\Designer\bin\libero.exe" "SCRIPT:E:/Libero_EDA/flow.tcl" "LOGFILE:E:/Libero_EDA/flow.log"
# 注意：脚本模式会拉起 GUI 窗口，结尾必须 close_project + exit。

# ---------------- 配置区（按项目/按机器改这几行） ----------------
set base      {E:/Libero_EDA}          ;# 工程根（换机时改成新机器的盘位）
set hdl_file  {dec2x4.v}                ;# 放在 $base/_src 下的源文件
set tb_file   {testbench.v}
set prj_name  {dec2x4}                 ;# 工程名 = .prjx 名
set root_mod  {decoder2x4}             ;# 顶层模块名 = 编程文件名
set family    {ProASIC3}
set die       {A3P060}
set package   {100 VQFP}
set speed     {STD}
set hdl       {VERILOG}

set prj "$base/$prj_name"
set src "$base/_src"                   ;# 源码暂存区，必须与工程目录分开

# ---------------- 0. 前置校验 + 清场（重跑必须） ----------------
if {![file exists "$src/$hdl_file"]} {
    puts "ERROR: 源码不在 $src，先把 HDL 放到暂存区，避免下面清场时被删"
    exit
}
file delete -force $prj

# ---------------- 1. 新建工程 ----------------
# -location 就是工程目录本身，且必须不存在
new_project -location $prj -name $prj_name \
            -family $family -die $die -package $package -speed $speed -hdl $hdl

# ---------------- 2. 放源码并导入 ----------------
# 若源码先放在工程目录内，会被 file delete 删掉：先移到 $base/_src
file copy -force "$src/$hdl_file" "$prj/hdl/$hdl_file"
file copy -force "$src/$tb_file"  "$prj/stimulus/$tb_file"

import_files -hdl_source "$prj/hdl/$hdl_file"
import_files -stimulus   "$prj/stimulus/$tb_file"
set_root $root_mod

# ---------------- 3. 综合 ----------------
puts "=== SYNTHESIZE ==="
if {[catch {run_tool -name {SYNTHESIZE}} e]} { puts "SYNTHESIZE_FAIL: $e" } else { puts "SYNTHESIZE_OK" }

# ---------------- 4. 布局布线（含 Compile） ----------------
puts "=== PLACEROUTE ==="
if {[catch {run_tool -name {PLACEROUTE}} e]} { puts "PLACEROUTE_FAIL: $e" } else { puts "PLACEROUTE_OK" }

# ---------------- 5. 时序校验 ----------------
puts "=== VERIFYTIMING ==="
if {[catch {run_tool -name {VERIFYTIMING}} e]} { puts "VERIFYTIMING_FAIL: $e" } else { puts "VERIFYTIMING_OK" }

# ---------------- 6. 反标（生成 .sdf，供后仿） ----------------
# 11.9 没有 BACKANNOTATE 这个 tool_name，必须用 generate_ba_files
puts "=== BACKANNOTATE ==="
if {[catch {generate_ba_files -adb "$prj/designer/impl1/$root_mod.adb"} e]} {
    puts "BACKANNOTATE_FAIL: $e"
} else {
    puts "BACKANNOTATE_OK"
}

# ---------------- 7. 生成编程文件 ----------------
# ProASIC3/Fusion  -> GENERATEPROGRAMMINGDATA，产物 designer/impl1/<root>.pdb
# SmartFusion2/IGLOO2 -> 改用 export_bitstream_file（STP/DAT）+ export_prog_job（.job）
puts "=== GENERATEPROGRAMMINGDATA ==="
if {[catch {run_tool -name {GENERATEPROGRAMMINGDATA}} e]} {
    puts "PRGDATA_FAIL: $e"
} else {
    puts "PRGDATA_OK"
}

# ---------------- 8. 收尾 ----------------
puts "FLOW_DONE"
close_project -save 1
exit

# 验收（另跑）：看 designer/impl1/<root>_prgdata_log.rpt 里的 CHECKSUM，
# 以及 <root>_maxdelay_timingviolations_report.txt 是否为 No Path。
