# DevOps Monitoring System

## Overview
A comprehensive Python-based DevOps monitoring and auto-remediation system with visual dashboards. This application monitors system resources (CPU, RAM, disk, network) and services, automatically detects anomalies, takes corrective actions, and provides detailed visualizations.

## Architecture

### Core Modules

1. **config.py** - Configuration module
   - Alert thresholds for CPU, memory, disk, network
   - Service definitions and criticality levels
   - Remediation settings

2. **database.py** - SQLite database module
   - Stores metrics history, incidents, and actions
   - Provides query methods for analytics

3. **system_monitor.py** - System metrics collection
   - Uses psutil for cross-platform monitoring
   - Collects CPU, RAM, disk, and network metrics

4. **service_monitor.py** - Service status monitoring
   - Checks service status via systemctl
   - Provides simulation mode for demo

5. **remediation.py** - Auto-remediation engine
   - Automatic service restarts
   - Disk cleanup for temp files
   - Action logging and cooldown management

6. **monitoring_engine.py** - Main orchestrator
   - Coordinates all monitoring components
   - Runs periodic checks in background thread
   - Manages state and callbacks

7. **app.py** - Streamlit dashboard
   - Real-time metrics visualization
   - Interactive charts with Plotly
   - Incident and action history
   - Configuration panel

## Features

### Monitoring
- Real-time CPU, RAM, disk, and network monitoring
- Configurable alert thresholds (warning/critical)
- Service status tracking (nginx, mysql, ssh, etc.)

### Auto-Remediation
- Automatic service restart on failure
- Temp file cleanup when disk is critical
- Cooldown to prevent restart loops
- All actions logged to database

### Visualization
- Gauge charts for current resource usage
- Time-series plots for historical data
- Bar charts for incidents by type
- Pie charts for severity distribution
- Action success/failure statistics

## Technology Stack
- Python 3.11
- Streamlit (web dashboard)
- Plotly (interactive charts)
- Pandas (data manipulation)
- psutil (system metrics)
- SQLite (data storage)

## Running the Application
```bash
streamlit run app.py --server.port 5000
```

## Project Structure
```
├── app.py                 # Streamlit dashboard
├── config.py              # Configuration and thresholds
├── database.py            # SQLite database operations
├── system_monitor.py      # System metrics collection
├── service_monitor.py     # Service status monitoring
├── remediation.py         # Auto-remediation actions
├── monitoring_engine.py   # Main monitoring orchestrator
├── monitoring.db          # SQLite database (auto-created)
└── replit.md              # This documentation
```

## User Preferences
- Language: French interface
- Charts: Plotly for interactive visualizations
- Database: SQLite for simplicity
