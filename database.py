"""
Database module for storing metrics, incidents, and actions.
Uses SQLite for persistent storage.
"""

import sqlite3
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from config import MONITORING_CONFIG


class MonitoringDatabase:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or MONITORING_CONFIG["logging"]["database_path"]
        self._init_database()
    
    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_database(self):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                cpu_percent REAL,
                memory_percent REAL,
                disk_percent REAL,
                network_bytes_sent INTEGER,
                network_bytes_recv INTEGER,
                network_mbps_sent REAL,
                network_mbps_recv REAL
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                incident_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                service_name TEXT,
                resource_type TEXT,
                current_value REAL,
                threshold_value REAL,
                message TEXT,
                resolved BOOLEAN DEFAULT 0,
                resolved_at DATETIME
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                incident_id INTEGER,
                action_type TEXT NOT NULL,
                target TEXT,
                success BOOLEAN,
                details TEXT,
                FOREIGN KEY (incident_id) REFERENCES incidents(id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS service_status (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                service_name TEXT NOT NULL,
                is_running BOOLEAN,
                status_message TEXT
            )
        """)
        
        conn.commit()
        conn.close()
    
    def log_metrics(self, cpu: float, memory: float, disk: float,
                    net_sent: int, net_recv: int, 
                    net_mbps_sent: float = 0, net_mbps_recv: float = 0):
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO metrics (cpu_percent, memory_percent, disk_percent,
                                network_bytes_sent, network_bytes_recv,
                                network_mbps_sent, network_mbps_recv)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (cpu, memory, disk, net_sent, net_recv, net_mbps_sent, net_mbps_recv))
        conn.commit()
        conn.close()
    
    def log_incident(self, incident_type: str, severity: str, 
                     service_name: str = None, resource_type: str = None,
                     current_value: float = None, threshold_value: float = None,
                     message: str = None) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO incidents (incident_type, severity, service_name,
                                  resource_type, current_value, threshold_value, message)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (incident_type, severity, service_name, resource_type, 
              current_value, threshold_value, message))
        incident_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return incident_id
    
    def log_action(self, action_type: str, target: str, 
                   success: bool, details: str = None,
                   incident_id: int = None):
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO actions (incident_id, action_type, target, success, details)
            VALUES (?, ?, ?, ?, ?)
        """, (incident_id, action_type, target, success, details))
        conn.commit()
        conn.close()
    
    def log_service_status(self, service_name: str, is_running: bool, 
                          status_message: str = None):
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO service_status (service_name, is_running, status_message)
            VALUES (?, ?, ?)
        """, (service_name, is_running, status_message))
        conn.commit()
        conn.close()
    
    def resolve_incident(self, incident_id: int):
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE incidents SET resolved = 1, resolved_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (incident_id,))
        conn.commit()
        conn.close()
    
    def get_metrics_history(self, hours: int = 24) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cutoff = datetime.now() - timedelta(hours=hours)
        cursor.execute("""
            SELECT * FROM metrics 
            WHERE timestamp > ?
            ORDER BY timestamp ASC
        """, (cutoff.isoformat(),))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def get_incidents(self, limit: int = 100, 
                      include_resolved: bool = True) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        if include_resolved:
            cursor.execute("""
                SELECT * FROM incidents 
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))
        else:
            cursor.execute("""
                SELECT * FROM incidents 
                WHERE resolved = 0
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def get_actions(self, limit: int = 100) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT a.*, i.incident_type, i.service_name, i.resource_type
            FROM actions a
            LEFT JOIN incidents i ON a.incident_id = i.id
            ORDER BY a.timestamp DESC
            LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def get_incident_stats(self) -> Dict[str, int]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT incident_type, COUNT(*) as count
            FROM incidents
            GROUP BY incident_type
        """)
        rows = cursor.fetchall()
        conn.close()
        return {row['incident_type']: row['count'] for row in rows}
    
    def get_action_stats(self) -> Dict[str, Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT action_type, 
                   COUNT(*) as total,
                   SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) as success_count,
                   SUM(CASE WHEN success = 0 THEN 1 ELSE 0 END) as failure_count
            FROM actions
            GROUP BY action_type
        """)
        rows = cursor.fetchall()
        conn.close()
        return {row['action_type']: {
            'total': row['total'],
            'success': row['success_count'],
            'failure': row['failure_count']
        } for row in rows}
    
    def get_service_status_history(self, service_name: str = None, 
                                   hours: int = 24) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cutoff = datetime.now() - timedelta(hours=hours)
        
        if service_name:
            cursor.execute("""
                SELECT * FROM service_status 
                WHERE service_name = ? AND timestamp > ?
                ORDER BY timestamp DESC
            """, (service_name, cutoff.isoformat()))
        else:
            cursor.execute("""
                SELECT * FROM service_status 
                WHERE timestamp > ?
                ORDER BY timestamp DESC
            """, (cutoff.isoformat(),))
        
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def cleanup_old_data(self, hours: int = None):
        hours = hours or MONITORING_CONFIG["logging"]["max_metrics_history_hours"]
        cutoff = datetime.now() - timedelta(hours=hours)
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM metrics WHERE timestamp < ?", 
                      (cutoff.isoformat(),))
        cursor.execute("DELETE FROM service_status WHERE timestamp < ?", 
                      (cutoff.isoformat(),))
        
        conn.commit()
        conn.close()
