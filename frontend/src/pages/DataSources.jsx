import React, { useState, useEffect } from 'react';
import { Database, CheckCircle, RefreshCw, Zap, BarChart2, ShoppingCart, Cloud } from 'lucide-react';
import './DataSources.css';

const API = 'http://localhost:8000/api/v1';

const SOURCE_ICONS = {
  'ERP (Zoho Books)':       ShoppingCart,
  'CRM (HubSpot)':          BarChart2,
  'Analytics (Mixpanel)':   Zap,
  'Data Warehouse (BigQuery)': Cloud,
};

export default function DataSources() {
  const [status,    setStatus]    = useState(null);
  const [rawData,   setRawData]   = useState(null);
  const [loading,   setLoading]   = useState(true);
  const [refreshing,setRefreshing]= useState(false);
  const [expanded,  setExpanded]  = useState(null);

  const fetchStatus = async () => {
    try {
      const [statRes, rawRes] = await Promise.all([
        fetch(`${API}/integrations/status`),
        fetch(`${API}/integrations/pull`),
      ]);
      setStatus(await statRes.json());
      setRawData(await rawRes.json());
    } catch (err) {
      console.error('Integration fetch failed:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => { fetchStatus(); }, []);

  const handleRefresh = () => { setRefreshing(true); fetchStatus(); };

  const formatTime = iso => iso ? new Date(iso).toLocaleTimeString() : '—';
  const formatVal = v => {
    if (typeof v === 'number') {
      if (Math.abs(v) >= 1_000_000) return `$${(v/1e6).toFixed(2)}M`;
      if (Math.abs(v) >= 1_000)     return `$${(v/1000).toFixed(1)}K`;
      return v % 1 === 0 ? v.toLocaleString() : v.toFixed(2);
    }
    return String(v);
  };

  // Map raw source data to display
  const rawMap = rawData ? {
    'ERP (Zoho Books)':       rawData.erp,
    'CRM (HubSpot)':          rawData.crm,
    'Analytics (Mixpanel)':   rawData.analytics,
    'Data Warehouse (BigQuery)': rawData.data_warehouse,
  } : {};

  return (
    <div className="ds-container">
      <div className="ds-header">
        <div>
          <h1><Database size={22} style={{ verticalAlign: 'middle', marginRight: 8 }} />Data Sources</h1>
          <p>Live status of all integrated data pipelines — ERP, CRM, Analytics, and Data Warehouse</p>
        </div>
        <button className="secondary-btn" onClick={handleRefresh} disabled={refreshing}>
          <RefreshCw size={16} className={refreshing ? 'spin' : ''} />
          Refresh All
        </button>
      </div>

      {/* Overall health */}
      {status && (
        <div className="ds-health-banner glass">
          <CheckCircle size={20} className="text-success" />
          <div>
            <strong>All Systems Operational</strong>
            <span>Last pulled: {formatTime(status.pulled_at)}</span>
          </div>
          <div className="health-dots">
            {status.sources?.map(s => (
              <div key={s.name} className={`health-dot dot-${s.status}`} title={s.name} />
            ))}
          </div>
        </div>
      )}

      {loading ? (
        <div className="loading-state">Checking integrations…</div>
      ) : (
        <div className="ds-grid">
          {status?.sources?.map(src => {
            const Icon = SOURCE_ICONS[src.name] || Database;
            const raw  = rawMap[src.name] || {};
            const isOpen = expanded === src.name;
            return (
              <div key={src.name} className="ds-card glass">
                <div className="ds-card-header">
                  <div className="ds-icon-wrap"><Icon size={22} /></div>
                  <div className="ds-card-info">
                    <h3>{src.name}</h3>
                    <span className="ds-sync">Last synced: {formatTime(src.last_synced)}</span>
                  </div>
                  <span className={`ds-status-pill status-${src.status}`}>
                    {src.status}
                  </span>
                </div>

                {/* Metrics provided */}
                <div className="ds-metrics-chips">
                  {src.metrics?.map(m => (
                    <span key={m} className="metrics-chip">{m}</span>
                  ))}
                </div>

                {/* Expand raw data */}
                <button className="ds-expand-btn" onClick={() => setExpanded(isOpen ? null : src.name)}>
                  {isOpen ? 'Hide raw data ▲' : 'Show latest pull ▼'}
                </button>

                {isOpen && (
                  <div className="ds-raw-data">
                    <table className="ds-raw-table">
                      <tbody>
                        {Object.entries(raw)
                          .filter(([k]) => !['source','last_synced','status','department_spend'].includes(k))
                          .map(([k, v]) => (
                            <tr key={k}>
                              <td className="raw-key">{k.replace(/_/g,' ')}</td>
                              <td className="raw-val">{formatVal(v)}</td>
                            </tr>
                          ))}
                        {/* Dept spend sub-table */}
                        {raw.department_spend && Object.entries(raw.department_spend).map(([dept, val]) => (
                          <tr key={dept}>
                            <td className="raw-key">spend · {dept}</td>
                            <td className="raw-val">{formatVal(val)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
