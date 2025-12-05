"""
DevOps Monitoring Dashboard - Système de surveillance et auto-réparation
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import time

from config import MONITORING_CONFIG, INCIDENT_TYPES, ACTION_TYPES
from monitoring_engine import get_monitoring_engine

st.set_page_config(
    page_title="Surveillance DevOps",
    page_icon="🖥️",
    layout="wide"
)

def get_engine():
    if 'engine' not in st.session_state:
        st.session_state.engine = get_monitoring_engine()
        st.session_state.engine.start()
    return st.session_state.engine


def create_gauge(value, title, warning=70, critical=90):
    color = "red" if value >= critical else "orange" if value >= warning else "green"
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={'text': title},
        gauge={
            'axis': {'range': [0, 100]},
            'bar': {'color': color},
            'steps': [
                {'range': [0, warning], 'color': '#e8f5e9'},
                {'range': [warning, critical], 'color': '#fff3e0'},
                {'range': [critical, 100], 'color': '#ffebee'}
            ]
        }
    ))
    fig.update_layout(height=200, margin=dict(l=20, r=20, t=40, b=20))
    return fig


def create_timeline(metrics_history):
    if not metrics_history:
        return go.Figure().add_annotation(text="Pas de données", x=0.5, y=0.5, showarrow=False)
    
    df = pd.DataFrame(metrics_history)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    fig = make_subplots(rows=2, cols=2, subplot_titles=('CPU %', 'Mémoire %', 'Disque %', 'Réseau Mbps'))
    
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['cpu_percent'], name='CPU', line=dict(color='#2196F3')), row=1, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['memory_percent'], name='RAM', line=dict(color='#4CAF50')), row=1, col=2)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['disk_percent'], name='Disque', line=dict(color='#FF9800')), row=2, col=1)
    
    if 'network_mbps_recv' in df.columns:
        fig.add_trace(go.Scatter(x=df['timestamp'], y=df['network_mbps_recv'], name='Réseau', line=dict(color='#E91E63')), row=2, col=2)
    
    fig.update_layout(height=400, showlegend=False)
    return fig


def main():
    engine = get_engine()
    state = engine.get_state()
    
    st.title("🖥️ Surveillance Système DevOps")
    
    col_refresh, col_sim = st.columns([1, 2])
    with col_refresh:
        if st.button("🔄 Actualiser"):
            engine.run_check_now()
            st.rerun()
    with col_sim:
        sim_col1, sim_col2 = st.columns(2)
        with sim_col1:
            service = st.selectbox("Service", [s["name"] for s in MONITORING_CONFIG["services"]], label_visibility="collapsed")
        with sim_col2:
            if st.button("⚠️ Simuler panne"):
                engine.simulate_incident("service_down", service_name=service)
                engine.run_check_now()
                st.success(f"✅ Simulation terminée pour {service}: panne détectée → incident créé → service redémarré automatiquement")
                time.sleep(1)
                st.rerun()
    
    st.markdown("---")
    
    st.subheader("📊 Métriques en temps réel")
    
    metrics = state.current_metrics
    if metrics:
        th = MONITORING_CONFIG["thresholds"]
        c1, c2, c3, c4 = st.columns(4)
        
        with c1:
            st.plotly_chart(create_gauge(metrics.cpu_percent, "CPU", th["cpu"]["warning"], th["cpu"]["critical"]), key="cpu_gauge")
        with c2:
            st.plotly_chart(create_gauge(metrics.memory_percent, "RAM", th["memory"]["warning"], th["memory"]["critical"]), key="mem_gauge")
        with c3:
            st.plotly_chart(create_gauge(metrics.disk_percent, "Disque", th["disk"]["warning"], th["disk"]["critical"]), key="disk_gauge")
        with c4:
            net = max(metrics.network_mbps_sent, metrics.network_mbps_recv)
            st.metric("🌐 Réseau", f"{net:.2f} Mbps")
            st.metric("📤 Envoyé", f"{metrics.network_bytes_sent / 1024 / 1024:.1f} MB")
            st.metric("📥 Reçu", f"{metrics.network_bytes_recv / 1024 / 1024:.1f} MB")
    
    if state.active_alerts:
        st.subheader("🚨 Alertes actives")
        for resource, alert in state.active_alerts.items():
            if alert["severity"] == "critical":
                st.error(f"**CRITIQUE:** {alert['message']}")
            else:
                st.warning(f"**ATTENTION:** {alert['message']}")
    
    st.markdown("---")
    
    st.subheader("🔧 État des services")
    
    if state.service_statuses:
        cols = st.columns(6)
        for i, svc in enumerate(state.service_statuses):
            with cols[i % 6]:
                if svc.is_running:
                    st.success(f"✅ {svc.name}")
                else:
                    st.error(f"❌ {svc.name}")
    
    summary = engine.service_monitor.get_service_summary()
    st.caption(f"Total: {summary['total']} | En cours: {summary['running']} | Arrêtés: {summary['stopped']} | Critiques arrêtés: {summary['critical_stopped']}")
    
    st.markdown("---")
    
    col_left, col_right = st.columns(2)
    
    with col_left:
        st.subheader("📈 Historique des métriques (6h)")
        metrics_history = engine.get_metrics_history(6)
        st.plotly_chart(create_timeline(metrics_history), key="timeline")
    
    with col_right:
        st.subheader("⚠️ Incidents récents")
        incidents = engine.get_incidents(50)
        if incidents:
            df = pd.DataFrame(incidents)
            display_df = df[['timestamp', 'incident_type', 'severity', 'message']].copy()
            display_df['timestamp'] = pd.to_datetime(display_df['timestamp']).dt.strftime('%H:%M:%S')
            display_df['incident_type'] = display_df['incident_type'].map(lambda x: INCIDENT_TYPES.get(x, x))
            display_df.columns = ['Heure', 'Type', 'Sévérité', 'Message']
            st.dataframe(display_df.head(10), hide_index=True, height=300)
            st.caption(f"Total: {len(incidents)} incidents enregistrés")
        else:
            st.info("Aucun incident enregistré")
    
    st.markdown("---")
    
    col_actions, col_stats = st.columns(2)
    
    with col_actions:
        st.subheader("🔧 Actions correctives")
        actions = engine.get_actions(50)
        if actions:
            df = pd.DataFrame(actions)
            display_df = df[['timestamp', 'action_type', 'target', 'success', 'details']].copy()
            display_df['timestamp'] = pd.to_datetime(display_df['timestamp']).dt.strftime('%H:%M:%S')
            display_df['action_type'] = display_df['action_type'].map(lambda x: ACTION_TYPES.get(x, x))
            display_df['success'] = display_df['success'].map({1: '✅', 0: '❌', True: '✅', False: '❌'})
            display_df.columns = ['Heure', 'Action', 'Cible', 'Succès', 'Détails']
            st.dataframe(display_df.head(10), hide_index=True, height=250)
            st.caption(f"Total: {len(actions)} actions enregistrées")
        else:
            st.info("Aucune action enregistrée")
    
    with col_stats:
        st.subheader("📊 Statistiques des incidents")
        
        incident_stats = engine.get_incident_stats()
        if incident_stats:
            labels = [INCIDENT_TYPES.get(k, k) for k in incident_stats.keys()]
            values = list(incident_stats.values())
            fig = px.pie(names=labels, values=values, hole=0.4)
            fig.update_layout(height=280, showlegend=True, legend=dict(font=dict(size=9)))
            st.plotly_chart(fig, key="incident_pie")
        else:
            st.info("Pas de statistiques disponibles")
        
        action_stats = engine.get_action_stats()
        if action_stats:
            st.markdown("**Résumé des actions:**")
            for action_type, stats in action_stats.items():
                label = ACTION_TYPES.get(action_type, action_type)
                st.write(f"- {label}: {stats['success']} succès / {stats['failure']} échecs")
    
    st.markdown("---")
    st.caption(f"Dernière vérification: {state.last_check.strftime('%Y-%m-%d %H:%M:%S') if state.last_check else 'En attente...'}")


if __name__ == "__main__":
    main()
