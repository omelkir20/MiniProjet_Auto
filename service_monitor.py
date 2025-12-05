"""
Service monitoring module for checking the status of system services.
Supports systemctl on Linux systems and provides simulated status for demo.
"""

import subprocess
import platform
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from config import MONITORING_CONFIG


@dataclass
class ServiceStatus:
    name: str
    is_running: bool
    status_message: str
    last_check: datetime
    is_critical: bool


class ServiceMonitor:
    def __init__(self):
        self._services = MONITORING_CONFIG["services"]
        self._is_linux = platform.system() == "Linux"
        self._simulated_services = {}
        self._init_simulated_services()
    
    def _init_simulated_services(self):
        import random
        for service in self._services:
            self._simulated_services[service["name"]] = {
                "running": random.random() > 0.1,
                "last_change": datetime.now()
            }
    
    def _check_systemctl(self, service_name: str) -> Tuple[bool, str]:
        try:
            result = subprocess.run(
                ["systemctl", "is-active", service_name],
                capture_output=True,
                text=True,
                timeout=5
            )
            is_active = result.stdout.strip() == "active"
            status_msg = result.stdout.strip() if result.stdout else result.stderr.strip()
            return is_active, status_msg
        except subprocess.TimeoutExpired:
            return False, "Timeout lors de la vérification"
        except FileNotFoundError:
            return False, "systemctl non disponible"
        except Exception as e:
            return False, f"Erreur: {str(e)}"
    
    def _check_simulated(self, service_name: str) -> Tuple[bool, str]:
        if service_name in self._simulated_services:
            svc = self._simulated_services[service_name]
            if svc["running"]:
                return True, "active (simulation)"
            else:
                return False, "inactive (simulation)"
        return False, "Service non trouvé (simulation)"
    
    def check_service(self, service_name: str) -> ServiceStatus:
        service_config = next(
            (s for s in self._services if s["name"] == service_name),
            {"name": service_name, "critical": False}
        )
        
        if self._is_linux:
            is_running, status_msg = self._check_systemctl(service_name)
            if status_msg == "systemctl non disponible":
                is_running, status_msg = self._check_simulated(service_name)
        else:
            is_running, status_msg = self._check_simulated(service_name)
        
        return ServiceStatus(
            name=service_name,
            is_running=is_running,
            status_message=status_msg,
            last_check=datetime.now(),
            is_critical=service_config.get("critical", False)
        )
    
    def check_all_services(self) -> List[ServiceStatus]:
        statuses = []
        for service in self._services:
            status = self.check_service(service["name"])
            statuses.append(status)
        return statuses
    
    def get_stopped_services(self) -> List[ServiceStatus]:
        all_statuses = self.check_all_services()
        return [s for s in all_statuses if not s.is_running]
    
    def get_critical_stopped_services(self) -> List[ServiceStatus]:
        stopped = self.get_stopped_services()
        return [s for s in stopped if s.is_critical]
    
    def restart_service(self, service_name: str) -> Tuple[bool, str]:
        if self._is_linux:
            try:
                result = subprocess.run(
                    ["systemctl", "restart", service_name],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if result.returncode == 0:
                    return True, f"Service {service_name} redémarré avec succès"
                else:
                    return False, f"Échec: {result.stderr.strip()}"
            except subprocess.TimeoutExpired:
                return False, "Timeout lors du redémarrage"
            except FileNotFoundError:
                return self._restart_simulated(service_name)
            except Exception as e:
                return False, f"Erreur: {str(e)}"
        else:
            return self._restart_simulated(service_name)
    
    def _restart_simulated(self, service_name: str) -> Tuple[bool, str]:
        if service_name in self._simulated_services:
            self._simulated_services[service_name]["running"] = True
            self._simulated_services[service_name]["last_change"] = datetime.now()
            return True, f"Service {service_name} redémarré avec succès (simulation)"
        return False, f"Service {service_name} non trouvé (simulation)"
    
    def simulate_service_failure(self, service_name: str):
        if service_name in self._simulated_services:
            self._simulated_services[service_name]["running"] = False
            self._simulated_services[service_name]["last_change"] = datetime.now()
    
    def get_service_summary(self) -> Dict[str, int]:
        statuses = self.check_all_services()
        return {
            "total": len(statuses),
            "running": sum(1 for s in statuses if s.is_running),
            "stopped": sum(1 for s in statuses if not s.is_running),
            "critical_stopped": sum(1 for s in statuses if not s.is_running and s.is_critical)
        }
