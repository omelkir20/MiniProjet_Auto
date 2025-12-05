"""
Auto-remediation module for taking corrective actions.
Handles service restarts and disk cleanup operations.
"""

import os
import shutil
import glob
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from config import MONITORING_CONFIG, INCIDENT_TYPES, ACTION_TYPES
from database import MonitoringDatabase
from service_monitor import ServiceMonitor


@dataclass
class RemediationResult:
    action_type: str
    target: str
    success: bool
    message: str
    timestamp: datetime
    bytes_freed: int = 0


class AutoRemediation:
    def __init__(self, db: MonitoringDatabase, service_monitor: ServiceMonitor):
        self.db = db
        self.service_monitor = service_monitor
        self._config = MONITORING_CONFIG["remediation"]
        self._restart_history: Dict[str, List[datetime]] = {}
    
    def _can_restart_service(self, service_name: str) -> bool:
        if service_name not in self._restart_history:
            self._restart_history[service_name] = []
        
        cooldown = timedelta(seconds=self._config["restart_cooldown_seconds"])
        now = datetime.now()
        
        self._restart_history[service_name] = [
            t for t in self._restart_history[service_name]
            if now - t < cooldown
        ]
        
        return len(self._restart_history[service_name]) < self._config["max_restart_attempts"]
    
    def restart_service(self, service_name: str, incident_id: int = None) -> RemediationResult:
        if not self._config["auto_restart_services"]:
            return RemediationResult(
                action_type=ACTION_TYPES["RESTART_SERVICE"],
                target=service_name,
                success=False,
                message="Redémarrage automatique désactivé",
                timestamp=datetime.now()
            )
        
        if not self._can_restart_service(service_name):
            msg = f"Trop de tentatives de redémarrage pour {service_name} (max: {self._config['max_restart_attempts']})"
            self.db.log_action(
                action_type=ACTION_TYPES["RESTART_SERVICE"],
                target=service_name,
                success=False,
                details=msg,
                incident_id=incident_id
            )
            return RemediationResult(
                action_type=ACTION_TYPES["RESTART_SERVICE"],
                target=service_name,
                success=False,
                message=msg,
                timestamp=datetime.now()
            )
        
        success, message = self.service_monitor.restart_service(service_name)
        
        if success:
            self._restart_history[service_name].append(datetime.now())
        
        self.db.log_action(
            action_type=ACTION_TYPES["RESTART_SERVICE"],
            target=service_name,
            success=success,
            details=message,
            incident_id=incident_id
        )
        
        if success and incident_id:
            self.db.resolve_incident(incident_id)
        
        return RemediationResult(
            action_type=ACTION_TYPES["RESTART_SERVICE"],
            target=service_name,
            success=success,
            message=message,
            timestamp=datetime.now()
        )
    
    def cleanup_temp_files(self, incident_id: int = None) -> RemediationResult:
        if not self._config["auto_cleanup_temp"]:
            return RemediationResult(
                action_type=ACTION_TYPES["CLEANUP_TEMP"],
                target="temp_files",
                success=False,
                message="Nettoyage automatique désactivé",
                timestamp=datetime.now()
            )
        
        total_bytes_freed = 0
        cleaned_paths = []
        errors = []
        
        for temp_path in self._config["temp_cleanup_paths"]:
            if not os.path.exists(temp_path):
                continue
            
            try:
                for item in os.listdir(temp_path):
                    item_path = os.path.join(temp_path, item)
                    try:
                        if os.path.isfile(item_path):
                            size = os.path.getsize(item_path)
                            mtime = datetime.fromtimestamp(os.path.getmtime(item_path))
                            if datetime.now() - mtime > timedelta(hours=24):
                                os.remove(item_path)
                                total_bytes_freed += size
                                cleaned_paths.append(item_path)
                        elif os.path.isdir(item_path):
                            mtime = datetime.fromtimestamp(os.path.getmtime(item_path))
                            if datetime.now() - mtime > timedelta(hours=24):
                                size = sum(
                                    os.path.getsize(os.path.join(dp, f))
                                    for dp, dn, fn in os.walk(item_path)
                                    for f in fn
                                )
                                shutil.rmtree(item_path, ignore_errors=True)
                                total_bytes_freed += size
                                cleaned_paths.append(item_path)
                    except PermissionError:
                        pass
                    except Exception as e:
                        errors.append(f"{item_path}: {str(e)}")
            except PermissionError:
                errors.append(f"Accès refusé: {temp_path}")
            except Exception as e:
                errors.append(f"{temp_path}: {str(e)}")
        
        success = len(cleaned_paths) > 0 or len(errors) == 0
        mb_freed = total_bytes_freed / (1024 * 1024)
        
        if success:
            message = f"Nettoyage terminé: {len(cleaned_paths)} éléments supprimés, {mb_freed:.2f} MB libérés"
        else:
            message = f"Nettoyage partiel: {len(errors)} erreurs"
        
        self.db.log_action(
            action_type=ACTION_TYPES["CLEANUP_TEMP"],
            target=",".join(self._config["temp_cleanup_paths"]),
            success=success,
            details=message,
            incident_id=incident_id
        )
        
        if success and incident_id:
            self.db.resolve_incident(incident_id)
        
        return RemediationResult(
            action_type=ACTION_TYPES["CLEANUP_TEMP"],
            target="temp_files",
            success=success,
            message=message,
            timestamp=datetime.now(),
            bytes_freed=total_bytes_freed
        )
    
    def handle_cpu_alert(self, severity: str, value: float, 
                         threshold: float) -> Optional[int]:
        incident_type = "CPU_CRITICAL" if severity == "critical" else "CPU_WARNING"
        incident_id = self.db.log_incident(
            incident_type=incident_type,
            severity=severity,
            resource_type="cpu",
            current_value=value,
            threshold_value=threshold,
            message=f"Utilisation CPU: {value:.1f}% (seuil: {threshold}%)"
        )
        return incident_id
    
    def handle_memory_alert(self, severity: str, value: float, 
                           threshold: float) -> Optional[int]:
        incident_type = "MEMORY_CRITICAL" if severity == "critical" else "MEMORY_WARNING"
        incident_id = self.db.log_incident(
            incident_type=incident_type,
            severity=severity,
            resource_type="memory",
            current_value=value,
            threshold_value=threshold,
            message=f"Utilisation mémoire: {value:.1f}% (seuil: {threshold}%)"
        )
        return incident_id
    
    def handle_disk_alert(self, severity: str, value: float, 
                         threshold: float) -> Tuple[Optional[int], Optional[RemediationResult]]:
        incident_type = "DISK_CRITICAL" if severity == "critical" else "DISK_WARNING"
        incident_id = self.db.log_incident(
            incident_type=incident_type,
            severity=severity,
            resource_type="disk",
            current_value=value,
            threshold_value=threshold,
            message=f"Utilisation disque: {value:.1f}% (seuil: {threshold}%)"
        )
        
        result = None
        if severity == "critical":
            result = self.cleanup_temp_files(incident_id)
        
        return incident_id, result
    
    def handle_network_alert(self, severity: str, value: float, 
                            threshold: float) -> Optional[int]:
        incident_type = "NETWORK_CRITICAL" if severity == "critical" else "NETWORK_WARNING"
        incident_id = self.db.log_incident(
            incident_type=incident_type,
            severity=severity,
            resource_type="network",
            current_value=value,
            threshold_value=threshold,
            message=f"Utilisation réseau: {value:.2f} Mbps (seuil: {threshold} Mbps)"
        )
        return incident_id
    
    def handle_service_down(self, service_name: str) -> Tuple[int, Optional[RemediationResult]]:
        incident_id = self.db.log_incident(
            incident_type="SERVICE_DOWN",
            severity="critical",
            service_name=service_name,
            message=f"Service {service_name} arrêté"
        )
        
        result = self.restart_service(service_name, incident_id)
        
        return incident_id, result
