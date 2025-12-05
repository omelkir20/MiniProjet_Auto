"""
Main monitoring engine that orchestrates all monitoring components.
Runs periodic checks and coordinates remediation actions.
"""

import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from config import MONITORING_CONFIG
from database import MonitoringDatabase
from system_monitor import SystemMonitor, SystemMetrics
from service_monitor import ServiceMonitor, ServiceStatus
from remediation import AutoRemediation, RemediationResult


@dataclass
class MonitoringState:
    is_running: bool
    last_check: Optional[datetime]
    current_metrics: Optional[SystemMetrics]
    service_statuses: List[ServiceStatus]
    active_alerts: Dict[str, Dict]
    recent_actions: List[RemediationResult]


class MonitoringEngine:
    def __init__(self):
        self.db = MonitoringDatabase()
        self.system_monitor = SystemMonitor()
        self.service_monitor = ServiceMonitor()
        self.remediation = AutoRemediation(self.db, self.service_monitor)
        
        self._is_running = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._check_interval = MONITORING_CONFIG["check_interval_seconds"]
        self._callbacks: List[Callable[[MonitoringState], None]] = []
        
        self._current_state = MonitoringState(
            is_running=False,
            last_check=None,
            current_metrics=None,
            service_statuses=[],
            active_alerts={},
            recent_actions=[]
        )
    
    def add_callback(self, callback: Callable[[MonitoringState], None]):
        self._callbacks.append(callback)
    
    def _notify_callbacks(self):
        for callback in self._callbacks:
            try:
                callback(self._current_state)
            except Exception as e:
                print(f"Callback error: {e}")
    
    def _run_single_check(self):
        metrics = self.system_monitor.get_all_metrics()
        self._current_state.current_metrics = metrics
        
        self.db.log_metrics(
            cpu=metrics.cpu_percent,
            memory=metrics.memory_percent,
            disk=metrics.disk_percent,
            net_sent=metrics.network_bytes_sent,
            net_recv=metrics.network_bytes_recv,
            net_mbps_sent=metrics.network_mbps_sent,
            net_mbps_recv=metrics.network_mbps_recv
        )
        
        alerts = self.system_monitor.check_thresholds(metrics)
        self._current_state.active_alerts = alerts
        
        for resource, alert_info in alerts.items():
            if resource == "cpu":
                self.remediation.handle_cpu_alert(
                    alert_info["severity"],
                    alert_info["value"],
                    alert_info["threshold"]
                )
            elif resource == "memory":
                self.remediation.handle_memory_alert(
                    alert_info["severity"],
                    alert_info["value"],
                    alert_info["threshold"]
                )
            elif resource == "disk":
                incident_id, result = self.remediation.handle_disk_alert(
                    alert_info["severity"],
                    alert_info["value"],
                    alert_info["threshold"]
                )
                if result:
                    self._current_state.recent_actions.append(result)
            elif resource == "network":
                self.remediation.handle_network_alert(
                    alert_info["severity"],
                    alert_info["value"],
                    alert_info["threshold"]
                )
        
        service_statuses = self.service_monitor.check_all_services()
        self._current_state.service_statuses = service_statuses
        
        for status in service_statuses:
            self.db.log_service_status(
                service_name=status.name,
                is_running=status.is_running,
                status_message=status.status_message
            )
            
            if not status.is_running:
                incident_id, result = self.remediation.handle_service_down(status.name)
                if result:
                    self._current_state.recent_actions.append(result)
        
        if len(self._current_state.recent_actions) > 50:
            self._current_state.recent_actions = self._current_state.recent_actions[-50:]
        
        self._current_state.last_check = datetime.now()
        self._notify_callbacks()
    
    def _monitoring_loop(self):
        while self._is_running:
            try:
                self._run_single_check()
            except Exception as e:
                print(f"Monitoring error: {e}")
            
            for _ in range(self._check_interval):
                if not self._is_running:
                    break
                time.sleep(1)
    
    def start(self):
        if self._is_running:
            return
        
        self._is_running = True
        self._current_state.is_running = True
        self._monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self._monitor_thread.start()
        print("Monitoring démarré")
    
    def stop(self):
        self._is_running = False
        self._current_state.is_running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
        print("Monitoring arrêté")
    
    def run_check_now(self) -> MonitoringState:
        self._run_single_check()
        return self._current_state
    
    def get_state(self) -> MonitoringState:
        return self._current_state
    
    def set_check_interval(self, seconds: int):
        self._check_interval = max(5, seconds)
    
    def simulate_incident(self, incident_type: str, **kwargs):
        if incident_type == "service_down":
            service_name = kwargs.get("service_name", "nginx")
            self.service_monitor.simulate_service_failure(service_name)
        elif incident_type == "high_cpu":
            pass
        elif incident_type == "disk_full":
            pass
    
    def get_metrics_history(self, hours: int = 24) -> List[Dict]:
        return self.db.get_metrics_history(hours)
    
    def get_incidents(self, limit: int = 100) -> List[Dict]:
        return self.db.get_incidents(limit)
    
    def get_actions(self, limit: int = 100) -> List[Dict]:
        return self.db.get_actions(limit)
    
    def get_incident_stats(self) -> Dict[str, int]:
        return self.db.get_incident_stats()
    
    def get_action_stats(self) -> Dict[str, Dict]:
        return self.db.get_action_stats()
    
    def cleanup_old_data(self):
        self.db.cleanup_old_data()


_engine_instance: Optional[MonitoringEngine] = None


def get_monitoring_engine() -> MonitoringEngine:
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = MonitoringEngine()
    return _engine_instance
