#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""为每个 Libero 工程生成：引脚分配表.txt + 三段波形脚本(.bat/.do)

用法：改下面 CONFIG 里的工程列表，然后 python gen_project_docs.py
依赖：工程已经跑完布局布线（存在 designer/impl1/<root>_report_pin_byname.txt）。
"""
import os, re, datetime

MODELSIM = r"C:\Microsemi\Libero_SoC_v11.9\Modelsim\win32acoem\modelsim.exe"
PRE_LIB = "C:/Microsemi/Libero_SoC_v11.9/Designer/lib/modelsim/precompiled/vlog/proasic3"

# ---- 按项目改这里 ----------------------------------------------------------
PROJECTS = {
    r"E:\Libero_EDA\lab6\hc283": {
        "title": "74HC283 四位全加器", "root": "hc283", "tb": "tb_hc283", "run": "175ns",
        "waves": ["add wave -radix binary /tb_hc283/A", "add wave -radix binary /tb_hc283/B",
                  "add wave /tb_hc283/CI", "add wave -radix binary /tb_hc283/S",
                  "add wave /tb_hc283/CO"],
    },
    r"E:\Libero_EDA\lab6\hc4511": {
        "title": "74HC4511 扩展型七段译码器", "root": "hc4511", "tb": "tb_hc4511", "run": "185ns",
        "waves": ["add wave -radix binary /tb_hc4511/A", "add wave /tb_hc4511/EN1",
                  "add wave /tb_hc4511/EN2", "add wave -radix binary /tb_hc4511/SEG"],
    },
    r"E:\Libero_EDA\lab6\elevator": {
        "title": "电梯楼层请求优先级编码器", "root": "elevator", "tb": "tb_elevator", "run": "155ns",
        "waves": ["add wave -radix binary /tb_elevator/R", "add wave -radix binary /tb_elevator/L"],
    },
}
# ---------------------------------------------------------------------------

STAGES = {
    "wave_1_pre": ("pre-synthesis (RTL)", "hdl/{root}.v", None),
    "wave_2_syn": ("post-synthesis (netlist)", "synthesis/{root}.v", None),
    "wave_3_pl": ("post-layout (SDF)", "designer/impl1/{root}_ba.v", "designer/impl1/{root}_ba.sdf"),
}


def find_unused(proj):
    """综合报告里明确写了 'Input xxx is unused.' —— 比解析 HDL 可靠。"""
    sdir = os.path.join(proj, "synthesis")
    names = set()
    if os.path.isdir(sdir):
        for f in os.listdir(sdir):
            if f.endswith(".srr"):
                txt = open(os.path.join(sdir, f), errors="ignore").read()
                names |= set(re.findall(r"(?:Input|Output|Inout)\s+(\w+)\s+is unused", txt))
    return sorted(names)


def read_pin_report(proj, root):
    rpt = os.path.join(proj, "designer", "impl1", f"{root}_report_pin_byname.txt")
    if not os.path.exists(rpt):
        return None, []
    lines = open(rpt, errors="ignore").read().splitlines()
    info = {}
    for k in ("Design Name", "Family", "Die", "Package"):
        for l in lines:
            if l.startswith(k):
                info[k] = l.split(":", 1)[1].strip()
                break
    start = next((i for i, l in enumerate(lines) if l.startswith("-----")), None)
    rows = []
    if start is not None:
        for l in lines[start + 1:]:
            t = l.split()
            if len(t) >= 4 and t[0] != "Port":
                rows.append((t[0], t[1], t[3]))
    return info, rows


def find_unused_ports(proj):
    """兼容旧名。"""
    return find_unused(proj)


def write_pin_doc(proj, cfg):
    info, rows = read_pin_report(proj, cfg["root"])
    if info is None:
        print("  [skip] 没有引脚报告:", proj)
        return
    out = [
        "引脚分配表（Designer 自动分配）",
        "=" * 60,
        f"设计名称 : {cfg['title']}（{info.get('Design Name', cfg['root'])}）",
        f"器件系列 : {info.get('Family', '')}",
        f"芯片型号 : {info.get('Die', '')}",
        f"封装     : {info.get('Package', '')}",
        "引脚来源 : 布局布线后自动分配（Fixed=No）",
        f"生成时间 : {datetime.datetime.now():%Y-%m-%d %H:%M}",
        "",
        f"{'端口':<10}{'引脚':<8}{'I/O 单元':<18}",
        "-" * 60,
    ]
    for p, pin, func in rows:
        out.append(f"{p:<10}{pin:<8}{func:<18}")
    out += [
        "",
        "说明：以上引脚由 Libero 在布局布线时自动分配，未做手工锁定。",
        "      若要按实验箱接线，需在 MultiView Navigator 中手工锁定后重新布局。",
        f"      原始报告：designer/impl1/{cfg['root']}_report_pin_byname.txt",
    ]
    for port in find_unused(proj):
        out += [
            "",
            f"关于 {port}：",
            f"  {port} 不在上表中，不是漏配：综合工具判定它未参与逻辑（Synplify 报 \"Input {port} is unused.\"），",
            "  该端口在网表里只剩声明、没有 I/O buffer，因此布局时未分配引脚。",
            "  若实验要求保留该引脚，应把它真正写进译码逻辑（例如对全部输入写 16 项 case 直译真值表），",
            "  重新综合布局后即可分配到引脚。",
        ]
    dst = os.path.join(proj, "引脚分配表.txt")
    open(dst, "w", encoding="utf-8").write("\n".join(out) + "\n")
    unused = find_unused(proj)
    print(f"  [pin] {dst}  ({len(rows)} 个端口；未分配: {', '.join(unused) if unused else '无'})")


def write_wave_scripts(proj, cfg):
    for name, (desc, net_tpl, sdf_tpl) in STAGES.items():
        net = os.path.join(proj, net_tpl.format(root=cfg["root"])).replace(os.sep, "/")
        tb = os.path.join(proj, "stimulus", f"{cfg['tb']}.v").replace(os.sep, "/")
        sdf = ""
        if sdf_tpl:
            sdf_file = os.path.join(proj, sdf_tpl.format(root=cfg["root"])).replace(os.sep, "/")
            sdf = f"-sdfmax {{/{cfg['tb']}/u_dut={sdf_file}}}"
        do = "\n".join([
            f"vmap proasic3 {{{PRE_LIB}}}",
            "vlib work",
            f"vlog -vlog01compat -work work {{{net}}} {{{tb}}}",
            f"vsim -t 1ps -L proasic3 {sdf} work.{cfg['tb']}",
            *cfg["waves"],
            f"run {cfg['run']}",
            "",
        ])
        open(os.path.join(proj, name + ".do"), "w", encoding="ascii").write(do)

        bat = "\n".join([
            "@echo off",
            'cd /d "%~dp0"',
            f"rem {cfg['root']} - {desc}",
            f'start "" "{MODELSIM}" -do "do {proj.replace(os.sep, "/")}/{name}.do"',
            "",
        ])
        open(os.path.join(proj, name + ".bat"), "w", encoding="ascii").write(bat)
    print(f"  [wave] {proj}  三段脚本已生成")


if __name__ == "__main__":
    for proj, cfg in PROJECTS.items():
        print(proj)
        write_pin_doc(proj, cfg)
        write_wave_scripts(proj, cfg)
