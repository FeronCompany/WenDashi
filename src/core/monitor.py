"""实时性能与温度采集：CPU/内存/磁盘/网络/显卡。"""
import os
import subprocess
import time

import psutil

from .winutil import CREATE_NO_WINDOW, ps_json

_NV = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")

GPU_FIELDS = ("name,utilization.gpu,memory.used,memory.total,temperature.gpu,"
              "fan.speed,power.draw,power.limit,clocks.sm,clocks.max.sm")


def nvidia_smi(fields=GPU_FIELDS):
    if not os.path.exists(_NV):
        return []
    try:
        p = subprocess.run([_NV, f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
                           capture_output=True, timeout=4, creationflags=CREATE_NO_WINDOW)
        out = p.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return []
    gpus = []
    for line in out.splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) < 10:
            continue
        def f(i):
            try:
                return float(parts[i])
            except Exception:
                return None
        gpus.append({"name": parts[0], "util": f(1), "mem_used": (f(2) or 0) * 1024 * 1024,
                     "mem_total": (f(3) or 0) * 1024 * 1024, "temp": f(4), "fan": f(5),
                     "power": f(6), "power_limit": f(7), "clock": f(8), "clock_max": f(9)})
    return gpus


_TEMP_CACHE = {"t": 0.0, "data": None, "probing": False}


def probe_cpu_temp(max_age=120):
    """CPU 温度探测：优先硬件监控库，其次 ACPI 热区。"""
    if _TEMP_CACHE["data"] is not None and time.time() - _TEMP_CACHE["t"] < max_age:
        return _TEMP_CACHE["data"]
    script = r"""
$r = [ordered]@{ source=''; value=$null }
$found = $false
foreach($ns in @('root/LibreHardwareMonitor','root/OpenHardwareMonitor')){
  if($found){break}
  $s = Get-CimInstance -Namespace $ns -Class Sensor -ErrorAction SilentlyContinue |
       Where-Object { $_.SensorType -eq 'Temperature' -and $_.Value -gt 0 }
  if($s){
    $pkg = $s | Where-Object { $_.Name -match 'Package|Core \(Tctl|CPU' } | Sort-Object Value -Descending | Select-Object -First 1
    if(-not $pkg){ $pkg = $s | Sort-Object Value -Descending | Select-Object -First 1 }
    $r.source = 'LibreHardwareMonitor'; $r.value = [math]::Round($pkg.Value,1); $found = $true
  }
}
if(-not $found){
  $z = Get-CimInstance -Namespace root/WMI -Class MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue
  if($z){
    $t = ($z | Select-Object -First 1).CurrentTemperature
    if($t){ $r.source='ACPI 热区'; $r.value=[math]::Round($t/10.0-273.15,1); $found=$true }
  }
}
$r | ConvertTo-Json -Compress
"""
    data = ps_json(script, timeout=20, default={"source": "", "value": None})
    try:
        v = float(data.get("value")) if data.get("value") is not None else None
        if v is not None and not (0 < v < 120):
            v = None
    except Exception:
        v = None
    src = data.get("source") or ""
    data = {"source": src, "value": v, "kind": "acpi" if "ACPI" in src else "cpu"}
    _TEMP_CACHE.update(t=time.time(), data=data)
    return data


class Monitor:
    def __init__(self):
        self._last = None
        self._last_gpu = []
        self._tick = 0
        self.cpu_name = ""
        self.temp_supported = None
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)
        for p in psutil.process_iter(["cpu_percent"]):
            pass
        nvidia_smi("name")

    # ---------- 单项采样 ----------
    def _io_rates(self, now):
        cur = {"d": psutil.disk_io_counters(), "n": psutil.net_io_counters()}
        rates = {"disk_r": 0.0, "disk_w": 0.0, "net_up": 0.0, "net_down": 0.0}
        if self._last:
            dt = max(0.2, now - self._last["t"])
            if cur["d"] and self._last["d"]:
                rates["disk_r"] = (cur["d"].read_bytes - self._last["d"].read_bytes) / dt
                rates["disk_w"] = (cur["d"].write_bytes - self._last["d"].write_bytes) / dt
            if cur["n"] and self._last["n"]:
                rates["net_up"] = (cur["n"].bytes_sent - self._last["n"].bytes_sent) / dt
                rates["net_down"] = (cur["n"].bytes_recv - self._last["n"].bytes_recv) / dt
        self._last = {"t": now, **cur}
        return rates

    def _top_processes(self, limit=8):
        procs, ncpu = [], psutil.cpu_count() or 1
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
            try:
                info = p.info
                pid = info.get("pid") or 0
                name = info.get("name") or "?"
                if pid <= 4 or "Idle" in name:
                    continue
                cpu = (info.get("cpu_percent") or 0.0) / ncpu
                if cpu <= 0.05:
                    continue
                mem = info["memory_info"].rss if info.get("memory_info") else 0
                procs.append({"pid": pid, "name": name, "cpu": cpu, "mem": mem})
            except Exception:
                continue
        procs.sort(key=lambda x: (x["cpu"], x["mem"]), reverse=True)
        return procs[:limit]

    def sample(self, with_procs=True):
        now = time.time()
        self._tick += 1
        cpu = psutil.cpu_percent(interval=None)
        cores = psutil.cpu_percent(interval=None, percpu=True)
        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()
        rates = self._io_rates(now)

        if self._tick % 2 == 1 or not self._last_gpu:
            g = nvidia_smi()
            if g:
                self._last_gpu = g
        gpus = self._last_gpu

        temp = _TEMP_CACHE["data"] or {"source": "", "value": None, "kind": ""}
        cpu_temp = temp.get("value") if temp.get("kind") == "cpu" else None
        sys_temp = temp.get("value") if temp.get("kind") == "acpi" else None
        self.temp_supported = cpu_temp is not None

        freq = psutil.cpu_freq()
        snap = {
            "t": now, "cpu": cpu, "cores": cores,
            "freq": round(freq.current) if freq else 0,
            "freq_max": round(freq.max) if freq else 0,
            "mem": vm.percent, "mem_used": vm.used, "mem_total": vm.total,
            "swap": sw.percent,
            "cpu_temp": cpu_temp, "sys_temp": sys_temp,
            "temp_source": temp.get("source", ""),
            "gpus": gpus,
            "procs": self._top_processes() if with_procs else [],
            **rates,
        }
        return snap

    def cpu_temp(self):
        return probe_cpu_temp()


def gpu_total_memory():
    """返回 {显卡名: 显存字节}，用于修正 WMI 只报 4GB 的问题。"""
    if not os.path.exists(_NV):
        return {}
    try:
        p = subprocess.run([_NV, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, timeout=4, creationflags=CREATE_NO_WINDOW)
        out = p.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return {}
    result = {}
    for line in out.splitlines():
        parts = line.rsplit(",", 1)
        if len(parts) != 2:
            continue
        try:
            result[parts[0].strip()] = float(parts[1].strip()) * 1024 * 1024
        except ValueError:
            continue
    return result
