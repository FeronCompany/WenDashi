"""基于实时指标给出优化建议（规则引擎，纯本地计算）。"""
import os
import shutil

import psutil

from .winutil import human_size


def _add(items, level, title, detail, page=None):
    items.append({"level": level, "title": title, "detail": detail, "page": page})


def system_disk():
    drive = os.environ.get("SystemDrive", "C:") + "\\"
    try:
        return psutil.disk_usage(drive)
    except Exception:
        return None


def suggest(snap, info=None, junk_total=0):
    """返回建议列表：level ∈ high/medium/low/good。"""
    items = []
    info = info or {}
    cpu = snap.get("cpu") or 0
    mem = snap.get("mem") or 0
    procs = snap.get("procs") or []
    top = procs[0]["name"] if procs else None

    if cpu >= 88:
        _add(items, "high", f"CPU 占用高达 {cpu:.0f}%",
             f"当前负载主要由 {top or '后台进程'} 造成，可关闭不用的程序或检查是否有异常进程常驻。")
    elif cpu >= 65:
        _add(items, "medium", f"CPU 占用偏高（{cpu:.0f}%）",
             "短时高负载属正常，若持续偏高建议检查后台更新、杀毒扫描或占用较高的进程。")

    if mem >= 90:
        _add(items, "high", f"内存接近耗尽（{mem:.0f}%）",
             "关闭多余标签页与后台应用；若长期高于 85%，可考虑增加内存。")
    elif mem >= 78:
        _add(items, "medium", f"内存使用偏高（{mem:.0f}%）",
             "系统可能开始使用虚拟内存导致卡顿，建议排查常驻大户。")
    if (snap.get("swap") or 0) > 65:
        _add(items, "medium", f"虚拟内存压力较大（{snap.get('swap', 0):.0f}%）",
             "硬盘交换会明显拖慢响应，优先释放物理内存。")

    cpu_t = snap.get("cpu_temp")
    if cpu_t:
        if cpu_t >= 88:
            _add(items, "high", f"CPU 温度 {cpu_t:.0f}℃ 偏高",
                 "检查散热器安装与硅脂、清理机箱灰尘，必要时降低超频或电压。")
        elif cpu_t >= 78:
            _add(items, "medium", f"CPU 温度 {cpu_t:.0f}℃ 略高",
                 "建议改善机箱风道，长时间高负载下注意温度墙降频。")

    for g in snap.get("gpus") or []:
        temp, util = g.get("temp"), g.get("util")
        name = g.get("name", "显卡")
        if temp and temp >= 85:
            _add(items, "high", f"{name} 温度 {temp:.0f}℃ 过高",
                 "提高风扇转速曲线、清理灰尘，避免长时间满载导致降频。")
        elif temp and temp >= 78:
            _add(items, "medium", f"{name} 温度 {temp:.0f}℃ 偏高",
                 "属于可接受范围，若风扇噪音大可优化机箱风道。")
        mem_used, mem_total = g.get("mem_used") or 0, g.get("mem_total") or 0
        if mem_total and mem_used / mem_total > 0.92:
            _add(items, "medium", f"{name} 显存占用 {mem_used / mem_total * 100:.0f}%",
                 "显存接近满载时容易出现卡顿或材质降级，可降低画质/分辨率。")
        if util and util >= 98 and (temp or 0) < 75:
            _add(items, "good", f"{name} 满载运行，温度控制良好",
                 f"当前 GPU 占用 {util:.0f}%，温度 {temp:.0f}℃，散热表现正常。")

    du = system_disk()
    if du:
        free_pct = du.free / du.total * 100
        if free_pct < 8:
            _add(items, "high", f"系统盘仅剩 {human_size(du.free)}",
                 "空间不足会影响更新与虚拟内存，建议立即清理缓存与大文件。", "clean")
        elif free_pct < 15:
            _add(items, "medium", f"系统盘可用空间偏低（{free_pct:.0f}%）",
                 "建议清理临时文件与浏览器缓存，保持 15% 以上剩余空间。", "clean")

    if junk_total > 3 * 1024 ** 3:
        _add(items, "medium", f"检测到约 {human_size(junk_total)} 可清理垃圾",
             "临时文件与缓存占用较多，可一键清理释放空间。", "clean")

    startup = (info.get("counts") or {}).get("startup") or 0
    if startup >= 18:
        _add(items, "low", f"开机自启动项较多（{startup} 项）",
             "适当禁用非必要启动项可缩短开机时间、降低待机占用。", "registry")

    uptime_hours = 0
    try:
        import time
        uptime_hours = (time.time() - psutil.boot_time()) / 3600
    except Exception:
        pass
    if uptime_hours >= 240:
        _add(items, "low", "系统已连续运行较长时间",
             "建议重启一次以释放内存碎片并完成待定的系统更新。")

    if not items:
        _add(items, "good", "各项指标正常",
             "CPU、内存、温度与磁盘空间均在健康区间，继续保持。")
    return items


def health_score(snap):
    """0-100 的健康分，用于顶部总览。"""
    score = 100.0
    score -= max(0, (snap.get("cpu") or 0) - 45) * 0.35
    score -= max(0, (snap.get("mem") or 0) - 60) * 0.45
    t = snap.get("cpu_temp")
    if t:
        score -= max(0, t - 70) * 0.8
    for g in snap.get("gpus") or []:
        gt = g.get("temp") or 0
        score -= max(0, gt - 70) * 0.6
    du = system_disk()
    if du:
        free_pct = du.free / du.total * 100
        score -= max(0, 15 - free_pct) * 1.2
    return int(max(30, min(100, score)))
