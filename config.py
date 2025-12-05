"""
Configuration module for the DevOps Monitoring System.
Defines alert thresholds and monitoring parameters.
"""

MONITORING_CONFIG = {
    "check_interval_seconds": 30,
    
    "thresholds": {
        "cpu": {
            "warning": 70,
            "critical": 90,
            "unit": "%"
        },
        "memory": {
            "warning": 70,
            "critical": 90,
            "unit": "%"
        },
        "disk": {
            "warning": 80,
            "critical": 95,
            "unit": "%"
        },
        "network": {
            "warning_mbps": 100,
            "critical_mbps": 500,
            "unit": "Mbps"
        }
    },
    
    "services": [
        {"name": "nginx", "critical": True},
        {"name": "mysql", "critical": True},
        {"name": "ssh", "critical": True},
        {"name": "apache2", "critical": False},
        {"name": "postgresql", "critical": False},
        {"name": "redis", "critical": False},
    ],
    
    "remediation": {
        "auto_restart_services": True,
        "auto_cleanup_temp": True,
        "temp_cleanup_paths": ["/tmp", "/var/tmp"],
        "max_restart_attempts": 3,
        "restart_cooldown_seconds": 60
    },
    
    "logging": {
        "database_path": "monitoring.db",
        "log_file": "monitoring.log",
        "max_metrics_history_hours": 24
    }
}

INCIDENT_TYPES = {
    "SERVICE_DOWN": "Service arrêté",
    "SERVICE_RESTART_SUCCESS": "Service redémarré avec succès",
    "SERVICE_RESTART_FAILED": "Échec du redémarrage du service",
    "CPU_WARNING": "Avertissement CPU",
    "CPU_CRITICAL": "CPU critique",
    "MEMORY_WARNING": "Avertissement mémoire",
    "MEMORY_CRITICAL": "Mémoire critique",
    "DISK_WARNING": "Avertissement disque",
    "DISK_CRITICAL": "Disque critique",
    "DISK_CLEANUP": "Nettoyage disque effectué",
    "NETWORK_WARNING": "Avertissement réseau",
    "NETWORK_CRITICAL": "Réseau critique"
}

ACTION_TYPES = {
    "RESTART_SERVICE": "Redémarrage de service",
    "CLEANUP_TEMP": "Nettoyage fichiers temporaires",
    "ALERT_SENT": "Alerte envoyée",
    "LOG_INCIDENT": "Incident enregistré"
}
