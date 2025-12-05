"""
System monitoring module for tracking CPU, RAM, disk, and network metrics.
Uses psutil for cross-platform system metrics collection.
"""

import psutil
import time
from datetime import datetime
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
from config import MONITORING_CONFIG


@dataclass
class SystemMetrics:
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_used_gb: float
    memory_total_gb: float
    disk_percent: float
    disk_used_gb: float
    disk_total_gb: float
    network_bytes_sent: int
    network_bytes_recv: int
    network_mbps_sent: float
    network_mbps_recv: float


class SystemMonitor:
    def __init__(self):
        self._last_net_io = None
        self._last_net_time = None
        self._thresholds = MONITORING_CONFIG["thresholds"]
    
    def get_cpu_usage(self) -> float:
        return psutil.cpu_percent(interval=1)
    
    def get_memory_usage(self) -> Tuple[float, float, float]:
        mem = psutil.virtual_memory()
        percent = mem.percent
        used_gb = mem.used / (1024 ** 3)
        total_gb = mem.total / (1024 ** 3)
        return percent, used_gb, total_gb
    
    def get_disk_usage(self, path: str = "/") -> Tuple[float, float, float]:
        try:
            disk = psutil.disk_usage(path)
            percent = disk.percent
            used_gb = disk.used / (1024 ** 3)
            total_gb = disk.total / (1024 ** 3)
            return percent, used_gb, total_gb
        except Exception:
            return 0.0, 0.0, 0.0
    
    def get_network_usage(self) -> Tuple[int, int, float, float]:
        net_io = psutil.net_io_counters()
        current_time = time.time()
        
        bytes_sent = net_io.bytes_sent
        bytes_recv = net_io.bytes_recv
        mbps_sent = 0.0
        mbps_recv = 0.0
        
        if self._last_net_io and self._last_net_time:
            time_delta = current_time - self._last_net_time
            if time_delta > 0:
                sent_delta = bytes_sent - self._last_net_io.bytes_sent
                recv_delta = bytes_recv - self._last_net_io.bytes_recv
                mbps_sent = (sent_delta * 8) / (time_delta * 1_000_000)
                mbps_recv = (recv_delta * 8) / (time_delta * 1_000_000)
        
        self._last_net_io = net_io
        self._last_net_time = current_time
        
        return bytes_sent, bytes_recv, mbps_sent, mbps_recv
    
    def get_all_metrics(self) -> SystemMetrics:
        cpu = self.get_cpu_usage()
        mem_percent, mem_used, mem_total = self.get_memory_usage()
        disk_percent, disk_used, disk_total = self.get_disk_usage()
        net_sent, net_recv, net_mbps_sent, net_mbps_recv = self.get_network_usage()
        
        return SystemMetrics(
            timestamp=datetime.now(),
            cpu_percent=cpu,
            memory_percent=mem_percent,
            memory_used_gb=mem_used,
            memory_total_gb=mem_total,
            disk_percent=disk_percent,
            disk_used_gb=disk_used,
            disk_total_gb=disk_total,
            network_bytes_sent=net_sent,
            network_bytes_recv=net_recv,
            network_mbps_sent=net_mbps_sent,
            network_mbps_recv=net_mbps_recv
        )
    
    def check_thresholds(self, metrics: SystemMetrics) -> Dict[str, Dict]:
        alerts = {}
        
        cpu_thresh = self._thresholds["cpu"]
        if metrics.cpu_percent >= cpu_thresh["critical"]:
            alerts["cpu"] = {
                "severity": "critical",
                "value": metrics.cpu_percent,
                "threshold": cpu_thresh["critical"],
                "message": f"CPU critique: {metrics.cpu_percent:.1f}% (seuil: {cpu_thresh['critical']}%)"
            }
        elif metrics.cpu_percent >= cpu_thresh["warning"]:
            alerts["cpu"] = {
                "severity": "warning",
                "value": metrics.cpu_percent,
                "threshold": cpu_thresh["warning"],
                "message": f"Avertissement CPU: {metrics.cpu_percent:.1f}% (seuil: {cpu_thresh['warning']}%)"
            }
        
        mem_thresh = self._thresholds["memory"]
        if metrics.memory_percent >= mem_thresh["critical"]:
            alerts["memory"] = {
                "severity": "critical",
                "value": metrics.memory_percent,
                "threshold": mem_thresh["critical"],
                "message": f"Mémoire critique: {metrics.memory_percent:.1f}% (seuil: {mem_thresh['critical']}%)"
            }
        elif metrics.memory_percent >= mem_thresh["warning"]:
            alerts["memory"] = {
                "severity": "warning",
                "value": metrics.memory_percent,
                "threshold": mem_thresh["warning"],
                "message": f"Avertissement mémoire: {metrics.memory_percent:.1f}% (seuil: {mem_thresh['warning']}%)"
            }
        
        disk_thresh = self._thresholds["disk"]
        if metrics.disk_percent >= disk_thresh["critical"]:
            alerts["disk"] = {
                "severity": "critical",
                "value": metrics.disk_percent,
                "threshold": disk_thresh["critical"],
                "message": f"Disque critique: {metrics.disk_percent:.1f}% (seuil: {disk_thresh['critical']}%)"
            }
        elif metrics.disk_percent >= disk_thresh["warning"]:
            alerts["disk"] = {
                "severity": "warning",
                "value": metrics.disk_percent,
                "threshold": disk_thresh["warning"],
                "message": f"Avertissement disque: {metrics.disk_percent:.1f}% (seuil: {disk_thresh['warning']}%)"
            }
        
        net_thresh = self._thresholds["network"]
        max_net_mbps = max(metrics.network_mbps_sent, metrics.network_mbps_recv)
        if max_net_mbps >= net_thresh["critical_mbps"]:
            alerts["network"] = {
                "severity": "critical",
                "value": max_net_mbps,
                "threshold": net_thresh["critical_mbps"],
                "message": f"Réseau critique: {max_net_mbps:.2f} Mbps (seuil: {net_thresh['critical_mbps']} Mbps)"
            }
        elif max_net_mbps >= net_thresh["warning_mbps"]:
            alerts["network"] = {
                "severity": "warning",
                "value": max_net_mbps,
                "threshold": net_thresh["warning_mbps"],
                "message": f"Avertissement réseau: {max_net_mbps:.2f} Mbps (seuil: {net_thresh['warning_mbps']} Mbps)"
            }
        
        return alerts
    
    def get_process_list(self, top_n: int = 10) -> list:
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
            try:
                pinfo = proc.info
                processes.append({
                    'pid': pinfo['pid'],
                    'name': pinfo['name'],
                    'cpu_percent': pinfo['cpu_percent'] or 0,
                    'memory_percent': pinfo['memory_percent'] or 0
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        processes.sort(key=lambda x: x['cpu_percent'], reverse=True)
        return processes[:top_n]
