import React, { useState, useEffect } from 'react';
import { AlertTriangle, CheckCircle, Clock } from 'lucide-react';
import './Alerts.css';

export default function Alerts() {
  const [activeAlerts, setActiveAlerts] = useState([]);
  const [historyAlerts, setHistoryAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchAlerts = async () => {
    try {
      const activeRes = await fetch('http://localhost:8000/api/v1/anomalies/active');
      const activeData = await activeRes.json();
      setActiveAlerts(activeData);

      const historyRes = await fetch('http://localhost:8000/api/v1/anomalies/history');
      const historyData = await historyRes.json();
      setHistoryAlerts(historyData);
    } catch (err) {
      console.error("Failed to fetch alerts:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, []);

  const handleResolve = async (id) => {
    try {
      await fetch(`http://localhost:8000/api/v1/anomalies/${id}/resolve`, { method: 'POST' });
      await fetchAlerts();
    } catch (err) {
      console.error("Failed to resolve alert:", err);
    }
  };

  return (
    <div className="alerts-container">
      <div className="alerts-header">
        <h1>Anomaly Alerts</h1>
        <p>Automated detection of critical KPI deviations.</p>
      </div>

      <div className="alerts-content">
        <section className="active-alerts-section">
          <h2><AlertTriangle size={20} className="text-warning" /> Action Required</h2>
          {loading ? (
            <div className="loading-state">Loading alerts...</div>
          ) : activeAlerts.length === 0 ? (
            <div className="glass empty-state">
              <CheckCircle size={32} className="text-success" />
              <p>All clear. No active anomalies detected.</p>
            </div>
          ) : (
            <div className="alert-list">
              {activeAlerts.map(alert => (
                <div key={alert.id} className={`alert-card glass ${alert.severity.toLowerCase()}`}>
                  <div className="alert-card-header">
                    <div className="alert-title">
                      <span className={`severity-badge ${alert.severity.toLowerCase()}`}>{alert.severity}</span>
                      <h3>{alert.metric_name}</h3>
                    </div>
                    <span className="alert-time">
                      <Clock size={14} /> {new Date(alert.detected_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="alert-desc">{alert.description}</p>
                  <div className="alert-actions">
                    <button className="resolve-btn" onClick={() => handleResolve(alert.id)}>
                      Mark as Resolved
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="history-alerts-section">
          <h2><CheckCircle size={20} className="text-success" /> Recently Resolved</h2>
          {historyAlerts.length === 0 ? (
            <div className="glass empty-state-small">No resolved alerts to display.</div>
          ) : (
            <div className="alert-list-small">
              {historyAlerts.map(alert => (
                <div key={alert.id} className="alert-item-small glass">
                  <div className="alert-item-content">
                    <span className="metric-name">{alert.metric_name}</span>
                    <span className="alert-desc-small">{alert.description}</span>
                  </div>
                  <span className="resolved-time">Resolved {new Date(alert.resolved_at).toLocaleDateString()}</span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
