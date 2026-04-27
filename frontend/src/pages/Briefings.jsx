import React, { useState, useEffect } from 'react';
import { Calendar, Play, Clock, Globe } from 'lucide-react';
import { usePersona } from '../context/PersonaContext';
import './Briefings.css';

export default function Briefings() {
  const { persona } = usePersona();
  const [history, setHistory] = useState([]);
  const [signals, setSignals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [triggering, setTriggering] = useState(false);

  const fetchData = async () => {
    try {
      const [historyRes, signalsRes] = await Promise.all([
        fetch('http://localhost:8000/api/v1/briefings/history'),
        fetch('http://localhost:8000/api/v1/market/signals')
      ]);
      const historyData = await historyRes.json();
      const signalsData = await signalsRes.json();
      setHistory(historyData);
      setSignals(signalsData);
    } catch (err) {
      console.error("Failed to fetch briefings data:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleManualTrigger = async () => {
    setTriggering(true);
    try {
      await fetch('http://localhost:8000/api/v1/briefings/trigger', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ persona: persona })
      });
      await fetchData();
    } catch (err) {
      console.error("Failed to trigger briefing:", err);
    } finally {
      setTriggering(false);
    }
  };

  return (
    <div className="briefings-container">
      <div className="briefings-header">
        <div>
          <h1>Scheduled Briefings</h1>
          <p>Automated intelligence delivery & market signals.</p>
        </div>
        <button className="primary-btn" onClick={handleManualTrigger} disabled={triggering}>
          <Play size={18} />
          {triggering ? "Generating..." : `Trigger Now for ${persona}`}
        </button>
      </div>

      <div className="briefings-content">
        <div className="left-column">
          <div className="schedule-card glass">
            <h3><Calendar size={18} /> Upcoming Schedule</h3>
            <ul className="schedule-list">
              <li>
                <div className="schedule-time">07:00 IST</div>
                <div className="schedule-details">
                  <strong>Morning Briefing</strong>
                  <span>Target: CEO</span>
                </div>
              </li>
              <li>
                <div className="schedule-time">21:00 IST</div>
                <div className="schedule-details">
                  <strong>Night Briefing</strong>
                  <span>Target: CFO</span>
                </div>
              </li>
            </ul>
            <div className="event-triggers">
              <h4>Event Triggers</h4>
              <div className="tags">
                <span className="tag">Anomaly Detected</span>
                <span className="tag">Budget Breach</span>
              </div>
            </div>
          </div>

          <div className="history-card glass">
            <h3><Clock size={18} /> Briefing History</h3>
            {loading ? (
              <div className="loading-pulse">Loading history...</div>
            ) : history.length === 0 ? (
              <div className="empty-state-small">No briefings delivered yet.</div>
            ) : (
              <div className="history-list">
                {history.map(b => (
                  <div key={b.id} className="history-item">
                    <div className="h-item-header">
                      <span className="h-type">{b.trigger_type}</span>
                      <span className="h-time">{new Date(b.delivered_at).toLocaleString()}</span>
                    </div>
                    <div className="h-persona">To: {b.persona}</div>
                    {b.report_json?.headline && (
                      <p className="h-headline">"{b.report_json.headline}"</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="right-column">
          <div className="signals-card glass">
            <h3><Globe size={18} /> Live Market Signals</h3>
            <p className="signals-desc">Real-time external events tracked by the Market Agent.</p>
            
            {loading ? (
              <div className="loading-pulse">Scanning market...</div>
            ) : (
              <div className="signals-list">
                {signals.map(sig => (
                  <div key={sig.id} className="signal-item">
                    <div className="signal-header">
                      <h4>{sig.title}</h4>
                      <span className={`relevance-badge ${sig.relevance_score > 0.8 ? 'high' : 'medium'}`}>
                        {(sig.relevance_score * 100).toFixed(0)}% Match
                      </span>
                    </div>
                    <div className="signal-source">Source: {sig.source}</div>
                    <p className="signal-flash">{sig.flash_summary}</p>
                    <div className="signal-impacts">
                      {sig.impact_areas.map((ia, i) => <span key={i} className="impact-tag">{ia}</span>)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
