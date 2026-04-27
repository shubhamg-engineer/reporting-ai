import React, { useState, useEffect } from 'react';
import { Sparkles, MessageSquare, AlertTriangle, Link } from 'lucide-react';
import './Narratives.css';

export default function Narratives() {
  const [narrative, setNarrative] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const fetchNarrative = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/v1/narrative/latest');
      const data = await res.json();
      setNarrative(data);
    } catch (err) {
      console.error("Error fetching narrative:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNarrative();
  }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      // In a real app we'd fetch the latest KPIs first and send them
      const kpiRes = await fetch('http://localhost:8000/api/v1/kpi/latest?limit=10');
      const kpis = await kpiRes.json();
      
      const res = await fetch('http://localhost:8000/api/v1/narrative/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          kpis: kpis,
          persona: "CEO",
          context: "End of month review"
        })
      });
      const data = await res.json();
      setNarrative(data);
    } catch (err) {
      console.error("Error generating narrative:", err);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="narratives-container">
      <div className="narratives-header">
        <div>
          <h1>AI Narratives</h1>
          <p>The WHY behind the numbers.</p>
        </div>
        <button className="primary-btn generate-btn" onClick={handleGenerate} disabled={generating}>
          <Sparkles size={18} className={generating ? "pulse" : ""} />
          {generating ? "Reasoning..." : "Generate Fresh Narrative"}
        </button>
      </div>

      {loading ? (
        <div className="loading-state">Loading latest intelligence...</div>
      ) : narrative ? (
        <div className="narrative-report glass">
          <div className="report-header">
            <div className="report-title">
              <h2>{narrative.headline}</h2>
              <div className="confidence-badge">
                Confidence: {(narrative.confidence * 100).toFixed(0)}%
              </div>
            </div>
            <p className="summary-text">{narrative.summary}</p>
          </div>

          <div className="report-body">
            <h3><MessageSquare size={18} /> KPI Movements</h3>
            <div className="kpi-narrative-grid">
              {narrative.kpi_narratives?.map((kn, idx) => (
                <div key={idx} className={`kpi-narrative-card ${kn.severity.toLowerCase()}`}>
                  <div className="kpi-n-header">
                    <span className="metric">{kn.metric}</span>
                    <span className="value">{kn.value}</span>
                  </div>
                  <div className="direction-badge {kn.direction.toLowerCase()}">{kn.direction}</div>
                  <p className="why-text">{kn.why}</p>
                </div>
              ))}
            </div>

            {narrative.anomalies?.length > 0 && (
              <div className="anomalies-section">
                <h3><AlertTriangle size={18} /> Detected Anomalies</h3>
                <ul className="anomaly-list">
                  {narrative.anomalies.map((a, idx) => (
                    <li key={idx}><strong>{a.metric}</strong>: {a.description}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="empty-state">No narrative generated yet.</div>
      )}
    </div>
  );
}
