"""
DevOps Monitoring Dashboard - Streamlit Application
A comprehensive monitoring and auto-remediation system with visual dashboards.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import time

from config import MONITORING_CONFIG, INCIDENT_TYPES, ACTION_TYPES
from monitoring_engine import get_monitoring_engine, MonitoringEngine
from system_monitor import SystemMetrics
from service_monitor import ServiceStatus

st.set_page_config(
    page_title="DevOps Monitoring Dashboard",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .metric-card {
        background-color: #1E1E1E;
        border-radius: 10px;
        padding: 20px;
        margin: 10px 0;
    }
    .status-running {
        color: #00FF00;
        font-weight: bold;
    }
    .status-stopped {
        color: #FF0000;
        font-weight: bold;
    }
    .alert-warning {
        background-color: #FFA500;
        color: black;
        padding: 10px;
        border-radius: 5px;
    }
    .alert-critical {
        background-color: #FF0000;
        color: white;
        padding: 10px;
        border-radius: 5px;
    }
</style>
""", unsafe_allow_html=True)


def get_engine() -> MonitoringEngine:
    if 'engine' not in st.session_state:
        st.session_state.engine = get_monitoring_engine()
        st.session_state.engine.start()
    return st.session_state.engine


def format_bytes(bytes_val: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.2f} PB"


def create_gauge_chart(value: float, title: str, max_val: float = 100, 
                       warning_threshold: float = 70, critical_threshold: float = 90) -> go.Figure:
    if value >= critical_threshold:
        color = "red"
    elif value >= warning_threshold:
        color = "orange"
    else:
        color = "green"
    
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=value,
        domain={'x': [0, 1], 'y': [0, 1]},
        title={'text': title, 'font': {'size': 16}},
        gauge={
            'axis': {'range': [0, max_val], 'tickwidth': 1},
            'bar': {'color': color},
            'bgcolor': "white",
            'borderwidth': 2,
            'bordercolor': "gray",
            'steps': [
                {'range': [0, warning_threshold], 'color': 'rgba(0, 255, 0, 0.1)'},
                {'range': [warning_threshold, critical_threshold], 'color': 'rgba(255, 165, 0, 0.1)'},
                {'range': [critical_threshold, max_val], 'color': 'rgba(255, 0, 0, 0.1)'}
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': critical_threshold
            }
        }
    ))
    fig.update_layout(
        height=250,
        margin=dict(l=20, r=20, t=50, b=20),
        paper_bgcolor='rgba(0,0,0,0)',
        font={'color': 'white'}
    )
    return fig


def create_metrics_timeline(metrics_history: list) -> go.Figure:
    if not metrics_history:
        fig = go.Figure()
        fig.add_annotation(text="Pas de données disponibles", 
                          xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False)
        return fig
    
    df = pd.DataFrame(metrics_history)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=('CPU (%)', 'Mémoire (%)', 'Disque (%)', 'Réseau (Mbps)'),
        vertical_spacing=0.15,
        horizontal_spacing=0.1
    )
    
    fig.add_trace(
        go.Scatter(x=df['timestamp'], y=df['cpu_percent'], 
                   mode='lines', name='CPU', line=dict(color='#00BFFF')),
        row=1, col=1
    )
    
    fig.add_trace(
        go.Scatter(x=df['timestamp'], y=df['memory_percent'], 
                   mode='lines', name='Mémoire', line=dict(color='#00FF7F')),
        row=1, col=2
    )
    
    fig.add_trace(
        go.Scatter(x=df['timestamp'], y=df['disk_percent'], 
                   mode='lines', name='Disque', line=dict(color='#FFD700')),
        row=2, col=1
    )
    
    if 'network_mbps_recv' in df.columns:
        fig.add_trace(
            go.Scatter(x=df['timestamp'], y=df['network_mbps_recv'], 
                       mode='lines', name='Réseau (recv)', line=dict(color='#FF69B4')),
            row=2, col=2
        )
    
    fig.update_layout(
        height=500,
        showlegend=True,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': 'white'}
    )
    
    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='rgba(128,128,128,0.2)')
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='rgba(128,128,128,0.2)')
    
    return fig


def create_incidents_chart(incidents: list) -> go.Figure:
    if not incidents:
        fig = go.Figure()
        fig.add_annotation(text="Aucun incident enregistré", 
                          xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False)
        fig.update_layout(height=300)
        return fig
    
    df = pd.DataFrame(incidents)
    
    incident_counts = df['incident_type'].value_counts().reset_index()
    incident_counts.columns = ['Type', 'Nombre']
    
    colors = {
        'CPU_WARNING': '#FFA500',
        'CPU_CRITICAL': '#FF4500',
        'MEMORY_WARNING': '#FFA500',
        'MEMORY_CRITICAL': '#FF4500',
        'DISK_WARNING': '#FFA500',
        'DISK_CRITICAL': '#FF4500',
        'SERVICE_DOWN': '#FF0000',
        'NETWORK_WARNING': '#FFA500',
        'NETWORK_CRITICAL': '#FF4500'
    }
    
    incident_counts['Color'] = incident_counts['Type'].map(
        lambda x: colors.get(x, '#808080')
    )
    
    fig = px.bar(
        incident_counts, 
        x='Type', 
        y='Nombre',
        color='Type',
        color_discrete_map=colors,
        title='Nombre d\'incidents par type'
    )
    
    fig.update_layout(
        height=350,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': 'white'},
        showlegend=False
    )
    
    fig.update_xaxes(tickangle=45)
    
    return fig


def create_actions_chart(actions: list) -> go.Figure:
    if not actions:
        fig = go.Figure()
        fig.add_annotation(text="Aucune action enregistrée", 
                          xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False)
        fig.update_layout(height=300)
        return fig
    
    df = pd.DataFrame(actions)
    
    action_stats = df.groupby(['action_type', 'success']).size().reset_index(name='count')
    action_stats['success_label'] = action_stats['success'].map({1: 'Succès', 0: 'Échec', True: 'Succès', False: 'Échec'})
    
    fig = px.bar(
        action_stats,
        x='action_type',
        y='count',
        color='success_label',
        barmode='group',
        title='Actions correctives prises',
        color_discrete_map={'Succès': '#00FF7F', 'Échec': '#FF4500'}
    )
    
    fig.update_layout(
        height=350,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': 'white'},
        legend_title_text='Résultat'
    )
    
    return fig


def create_severity_pie_chart(incidents: list) -> go.Figure:
    if not incidents:
        fig = go.Figure()
        fig.add_annotation(text="Aucune donnée", 
                          xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False)
        fig.update_layout(height=300)
        return fig
    
    df = pd.DataFrame(incidents)
    severity_counts = df['severity'].value_counts()
    
    fig = go.Figure(data=[go.Pie(
        labels=severity_counts.index,
        values=severity_counts.values,
        hole=.4,
        marker_colors=['#FF4500' if s == 'critical' else '#FFA500' for s in severity_counts.index]
    )])
    
    fig.update_layout(
        title='Répartition par sévérité',
        height=300,
        paper_bgcolor='rgba(0,0,0,0)',
        font={'color': 'white'}
    )
    
    return fig


def main():
    engine = get_engine()
    
    st.sidebar.title("🖥️ DevOps Monitor")
    st.sidebar.markdown("---")
    
    page = st.sidebar.radio(
        "Navigation",
        ["📊 Tableau de bord", "📈 Métriques", "⚠️ Incidents", "🔧 Actions", "⚙️ Configuration"]
    )
    
    st.sidebar.markdown("---")
    
    if st.sidebar.button("🔄 Actualiser les données", use_container_width=True):
        engine.run_check_now()
        st.rerun()
    
    auto_refresh = st.sidebar.checkbox("Actualisation automatique", value=False)
    if auto_refresh:
        refresh_interval = st.sidebar.slider("Intervalle (secondes)", 5, 60, 30)
        time.sleep(refresh_interval)
        st.rerun()
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### Simulation")
    
    service_to_fail = st.sidebar.selectbox(
        "Service à arrêter",
        [s["name"] for s in MONITORING_CONFIG["services"]]
    )
    
    if st.sidebar.button("Simuler arrêt service", use_container_width=True):
        engine.simulate_incident("service_down", service_name=service_to_fail)
        engine.run_check_now()
        st.sidebar.success(f"Service {service_to_fail} arrêté (simulation)")
        st.rerun()
    
    state = engine.get_state()
    
    if page == "📊 Tableau de bord":
        st.title("📊 Tableau de bord de surveillance")
        
        if state.last_check:
            st.caption(f"Dernière vérification: {state.last_check.strftime('%Y-%m-%d %H:%M:%S')}")
        
        st.subheader("État du système")
        
        col1, col2, col3, col4 = st.columns(4)
        
        metrics = state.current_metrics
        if metrics:
            thresholds = MONITORING_CONFIG["thresholds"]
            
            with col1:
                st.plotly_chart(
                    create_gauge_chart(
                        metrics.cpu_percent, "CPU",
                        warning_threshold=thresholds["cpu"]["warning"],
                        critical_threshold=thresholds["cpu"]["critical"]
                    ),
                    use_container_width=True
                )
            
            with col2:
                st.plotly_chart(
                    create_gauge_chart(
                        metrics.memory_percent, "Mémoire",
                        warning_threshold=thresholds["memory"]["warning"],
                        critical_threshold=thresholds["memory"]["critical"]
                    ),
                    use_container_width=True
                )
            
            with col3:
                st.plotly_chart(
                    create_gauge_chart(
                        metrics.disk_percent, "Disque",
                        warning_threshold=thresholds["disk"]["warning"],
                        critical_threshold=thresholds["disk"]["critical"]
                    ),
                    use_container_width=True
                )
            
            with col4:
                net_speed = max(metrics.network_mbps_sent, metrics.network_mbps_recv)
                st.plotly_chart(
                    create_gauge_chart(
                        net_speed, "Réseau (Mbps)",
                        max_val=max(100, net_speed * 1.5),
                        warning_threshold=thresholds["network"]["warning_mbps"],
                        critical_threshold=thresholds["network"]["critical_mbps"]
                    ),
                    use_container_width=True
                )
        else:
            st.info("En attente des premières métriques...")
        
        if state.active_alerts:
            st.subheader("⚠️ Alertes actives")
            for resource, alert in state.active_alerts.items():
                if alert["severity"] == "critical":
                    st.error(f"🚨 {alert['message']}")
                else:
                    st.warning(f"⚠️ {alert['message']}")
        
        st.subheader("État des services")
        
        if state.service_statuses:
            cols = st.columns(3)
            for i, status in enumerate(state.service_statuses):
                with cols[i % 3]:
                    if status.is_running:
                        st.success(f"✅ {status.name}")
                    else:
                        st.error(f"❌ {status.name}")
        else:
            st.info("Vérification des services en cours...")
        
        summary = engine.service_monitor.get_service_summary()
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total services", summary["total"])
        col2.metric("En cours", summary["running"], delta=None)
        col3.metric("Arrêtés", summary["stopped"], delta=None, delta_color="inverse")
        col4.metric("Critiques arrêtés", summary["critical_stopped"], delta=None, delta_color="inverse")
        
        if state.recent_actions:
            st.subheader("🔧 Actions récentes")
            for action in state.recent_actions[-5:]:
                if action.success:
                    st.success(f"✅ {action.action_type}: {action.message}")
                else:
                    st.error(f"❌ {action.action_type}: {action.message}")
    
    elif page == "📈 Métriques":
        st.title("📈 Historique des métriques")
        
        hours = st.slider("Période (heures)", 1, 24, 6)
        metrics_history = engine.get_metrics_history(hours)
        
        st.plotly_chart(create_metrics_timeline(metrics_history), use_container_width=True)
        
        if metrics_history:
            st.subheader("Statistiques")
            df = pd.DataFrame(metrics_history)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("CPU moyen", f"{df['cpu_percent'].mean():.1f}%")
                st.metric("CPU max", f"{df['cpu_percent'].max():.1f}%")
            
            with col2:
                st.metric("Mémoire moyenne", f"{df['memory_percent'].mean():.1f}%")
                st.metric("Mémoire max", f"{df['memory_percent'].max():.1f}%")
            
            with col3:
                st.metric("Disque moyen", f"{df['disk_percent'].mean():.1f}%")
                st.metric("Disque max", f"{df['disk_percent'].max():.1f}%")
            
            st.subheader("Données brutes")
            st.dataframe(df.tail(50), use_container_width=True)
    
    elif page == "⚠️ Incidents":
        st.title("⚠️ Historique des incidents")
        
        incidents = engine.get_incidents(limit=200)
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.plotly_chart(create_incidents_chart(incidents), use_container_width=True)
        
        with col2:
            st.plotly_chart(create_severity_pie_chart(incidents), use_container_width=True)
        
        stats = engine.get_incident_stats()
        if stats:
            st.subheader("Statistiques des incidents")
            
            stat_cols = st.columns(len(stats) if len(stats) <= 5 else 5)
            for i, (incident_type, count) in enumerate(stats.items()):
                stat_cols[i % 5].metric(
                    INCIDENT_TYPES.get(incident_type, incident_type),
                    count
                )
        
        st.subheader("Liste des incidents")
        if incidents:
            df = pd.DataFrame(incidents)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df['type_label'] = df['incident_type'].map(lambda x: INCIDENT_TYPES.get(x, x))
            
            display_cols = ['timestamp', 'type_label', 'severity', 'service_name', 'resource_type', 'message', 'resolved']
            available_cols = [c for c in display_cols if c in df.columns]
            
            st.dataframe(df[available_cols].head(50), use_container_width=True)
        else:
            st.info("Aucun incident enregistré")
    
    elif page == "🔧 Actions":
        st.title("🔧 Actions correctives")
        
        actions = engine.get_actions(limit=200)
        
        st.plotly_chart(create_actions_chart(actions), use_container_width=True)
        
        action_stats = engine.get_action_stats()
        if action_stats:
            st.subheader("Statistiques des actions")
            
            for action_type, stats in action_stats.items():
                col1, col2, col3 = st.columns(3)
                col1.metric(
                    ACTION_TYPES.get(action_type, action_type),
                    f"{stats['total']} total"
                )
                col2.metric("Succès", stats['success'])
                col3.metric("Échecs", stats['failure'])
        
        st.subheader("Historique des actions")
        if actions:
            df = pd.DataFrame(actions)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df['action_label'] = df['action_type'].map(lambda x: ACTION_TYPES.get(x, x))
            df['result'] = df['success'].map({1: '✅ Succès', 0: '❌ Échec', True: '✅ Succès', False: '❌ Échec'})
            
            display_cols = ['timestamp', 'action_label', 'target', 'result', 'details']
            available_cols = [c for c in display_cols if c in df.columns]
            
            st.dataframe(df[available_cols].head(50), use_container_width=True)
        else:
            st.info("Aucune action enregistrée")
    
    elif page == "⚙️ Configuration":
        st.title("⚙️ Configuration")
        
        st.subheader("Seuils d'alerte")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### CPU")
            st.write(f"- Avertissement: {MONITORING_CONFIG['thresholds']['cpu']['warning']}%")
            st.write(f"- Critique: {MONITORING_CONFIG['thresholds']['cpu']['critical']}%")
            
            st.markdown("### Mémoire")
            st.write(f"- Avertissement: {MONITORING_CONFIG['thresholds']['memory']['warning']}%")
            st.write(f"- Critique: {MONITORING_CONFIG['thresholds']['memory']['critical']}%")
        
        with col2:
            st.markdown("### Disque")
            st.write(f"- Avertissement: {MONITORING_CONFIG['thresholds']['disk']['warning']}%")
            st.write(f"- Critique: {MONITORING_CONFIG['thresholds']['disk']['critical']}%")
            
            st.markdown("### Réseau")
            st.write(f"- Avertissement: {MONITORING_CONFIG['thresholds']['network']['warning_mbps']} Mbps")
            st.write(f"- Critique: {MONITORING_CONFIG['thresholds']['network']['critical_mbps']} Mbps")
        
        st.subheader("Services surveillés")
        
        services_df = pd.DataFrame(MONITORING_CONFIG["services"])
        services_df['critical'] = services_df['critical'].map({True: '⚠️ Critique', False: 'Normal'})
        st.dataframe(services_df, use_container_width=True)
        
        st.subheader("Paramètres de remédiation")
        
        remediation_config = MONITORING_CONFIG["remediation"]
        st.write(f"- Redémarrage automatique: {'✅ Activé' if remediation_config['auto_restart_services'] else '❌ Désactivé'}")
        st.write(f"- Nettoyage automatique: {'✅ Activé' if remediation_config['auto_cleanup_temp'] else '❌ Désactivé'}")
        st.write(f"- Tentatives max de redémarrage: {remediation_config['max_restart_attempts']}")
        st.write(f"- Délai entre tentatives: {remediation_config['restart_cooldown_seconds']}s")
        
        st.subheader("Intervalle de vérification")
        new_interval = st.number_input(
            "Intervalle (secondes)",
            min_value=5,
            max_value=300,
            value=MONITORING_CONFIG["check_interval_seconds"]
        )
        
        if st.button("Appliquer l'intervalle"):
            engine.set_check_interval(new_interval)
            st.success(f"Intervalle mis à jour: {new_interval} secondes")
        
        st.subheader("Maintenance")
        
        if st.button("Nettoyer les anciennes données"):
            engine.cleanup_old_data()
            st.success("Données anciennes supprimées")


if __name__ == "__main__":
    main()
