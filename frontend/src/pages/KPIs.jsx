import React, { useState, useEffect } from 'react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine
} from 'recharts';
import { RefreshCw, Search, Filter, TrendingUp, TrendingDown, X, ChevronRight } from 'lucide-react';
import './KPIs.css';

const API = 'http://localhost:8000/api/v1';

const formatVal = (val, unit) => {
  if (!unit) return Number(val).toLocaleString();
  if (unit === 'USD') {
    if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
    if (val >= 1_000)     return `$${(val / 1_000).toFixed(1)}K`;
    return `$${val}`;
  }
  if (unit === '%')      return `${Number(val).toFixed(2)}%`;
  if (unit === 'Months') return `${Number(val).toFixed(1)} mo`;
  if (unit === 'x')      return `${Number(val).toFixed(2)}x`;
  if (unit === 'Count')  return Number(val).toLocaleString();
  return Number(val).toFixed(2);
};

const DEPARTMENTS = ['All', 'Company-wide', 'Sales', 'Marketing', 'Operations'];

export default function KPIs() {
  const [kpis,       setKpis]       = useState([]);
  const [loading,    setLoading]    = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [search,     setSearch]     = useState('');
  const [deptFilter, setDeptFilter] = useState('All');
  const [drillMetric,setDrillMetric]= useState(null);   // { metric_name, unit }
  const [trendData,  setTrendData]  = useState([]);
  const [trendLoading, setTrendLoading] = useState(false);

  const fetchKpis = async () => {
    try {
      const res  = await fetch(`${API}/kpi/snapshot`);
      const data = await res.json();
      setKpis(data);
    } catch (err) {
      console.error('Error fetching KPIs:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => { fetchKpis(); }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    await fetch(`${API}/kpi/refresh`, { method: 'POST' });
    await fetchKpis();
  };

  const handleDrillDown = async (kpi) => {
    setDrillMetric(kpi);
    setTrendLoading(true);
    try {
      const res  = await fetch(`${API}/kpi/trend?metric=${encodeURIComponent(kpi.metric_name)}&window=30d`);
      const data = await res.json();
      setTrendData(data.points.map(p => ({
        date:     new Date(p.timestamp).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
        value:    p.value,
        vs_budget: p.vs_budget,
      })));
    } catch {
      setTrendData([]);
    } finally {
      setTrendLoading(false);
    }
  };

  const filtered = kpis.filter(k => {
    const matchSearch = k.metric_name.toLowerCase().includes(search.toLowerCase());
    const matchDept   = deptFilter === 'All' || k.department === deptFilter;
    return matchSearch && matchDept;
  });

  return (
    <div className="kpi-explorer-container">
      {/* Header */}
      <div className="kpi-header">
        <div>
          <h1>KPI Explorer</h1>
          <p>Deep-dive into all financial metrics · click any row to see 30-day trend</p>
        </div>
        <div className="kpi-actions">
          <div className="search-box">
            <Search size={16} />
            <input type="text" placeholder="Search metrics…" value={search}
              onChange={e => setSearch(e.target.value)} />
          </div>
          <button className="primary-btn" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw size={16} className={refreshing ? 'spin' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* Dept filter tabs */}
      <div className="dept-tabs">
        {DEPARTMENTS.map(d => (
          <button key={d} className={`dept-tab ${deptFilter === d ? 'active' : ''}`}
            onClick={() => setDeptFilter(d)}>{d}</button>
        ))}
      </div>

      {/* Drill-down panel */}
      {drillMetric && (
        <div className="drill-panel glass">
          <div className="drill-header">
            <div>
              <h3>{drillMetric.metric_name} — 30-Day Trend</h3>
              <p>{drillMetric.department} · Source: {drillMetric.source}</p>
            </div>
            <button className="icon-btn" onClick={() => setDrillMetric(null)}><X size={18} /></button>
          </div>
          {trendLoading ? (
            <div className="loading-state">Loading trend…</div>
          ) : (
            <div className="drill-chart">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} interval={4} />
                  <YAxis stroke="#64748b" tick={{ fontSize: 11 }}
                    tickFormatter={v => formatVal(v, drillMetric.unit)} />
                  <Tooltip
                    contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 10 }}
                    formatter={v => [formatVal(v, drillMetric.unit)]}
                  />
                  {trendData.some(p => p.vs_budget != null) && (
                    <ReferenceLine y={0} stroke="#f59e0b" strokeDasharray="4 4" label={{ value: 'Budget', fill: '#f59e0b', fontSize: 11 }} />
                  )}
                  <Line type="monotone" dataKey="value" stroke="#3b82f6" strokeWidth={2.5} dot={{ r: 3 }} activeDot={{ r: 6 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
          {/* MoM / YoY summary */}
          <div className="drill-deltas">
            <div className="delta-cell">
              <span className="delta-label">MoM Change</span>
              <span className={`delta-val ${drillMetric.delta_mom >= 0 ? 'pos' : 'neg'}`}>
                {drillMetric.delta_mom != null ? `${drillMetric.delta_mom > 0 ? '+' : ''}${drillMetric.delta_mom.toFixed(2)}%` : '—'}
              </span>
            </div>
            <div className="delta-cell">
              <span className="delta-label">YoY Change</span>
              <span className={`delta-val ${drillMetric.delta_yoy >= 0 ? 'pos' : 'neg'}`}>
                {drillMetric.delta_yoy != null ? `${drillMetric.delta_yoy > 0 ? '+' : ''}${drillMetric.delta_yoy.toFixed(2)}%` : '—'}
              </span>
            </div>
            <div className="delta-cell">
              <span className="delta-label">vs Budget</span>
              <span className={`delta-val ${drillMetric.vs_budget >= 0 ? 'neg' : 'pos'}`}>
                {drillMetric.vs_budget != null ? `${drillMetric.vs_budget > 0 ? '+' : ''}${drillMetric.vs_budget.toFixed(2)}%` : '—'}
              </span>
            </div>
            <div className="delta-cell">
              <span className="delta-label">Confidence</span>
              <span className="delta-val pos">{drillMetric.confidence != null ? `${(drillMetric.confidence * 100).toFixed(0)}%` : '—'}</span>
            </div>
          </div>
        </div>
      )}

      {/* KPI Table */}
      {loading ? (
        <div className="loading-state">Loading metrics…</div>
      ) : (
        <div className="kpi-table-container glass">
          <table className="kpi-table">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Value</th>
                <th>MoM</th>
                <th>YoY</th>
                <th>vs Budget</th>
                <th>Department</th>
                <th>Source</th>
                <th>Confidence</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(kpi => (
                <tr key={kpi.id} className="kpi-row" onClick={() => handleDrillDown(kpi)}>
                  <td className="metric-name">{kpi.metric_name}</td>
                  <td className="metric-value">{formatVal(kpi.value, kpi.unit)}</td>
                  <td>
                    {kpi.delta_mom != null ? (
                      <span className={`inline-delta ${kpi.delta_mom >= 0 ? 'pos' : 'neg'}`}>
                        {kpi.delta_mom >= 0 ? <TrendingUp size={13}/> : <TrendingDown size={13}/>}
                        {Math.abs(kpi.delta_mom).toFixed(1)}%
                      </span>
                    ) : '—'}
                  </td>
                  <td>
                    {kpi.delta_yoy != null ? (
                      <span className={`inline-delta ${kpi.delta_yoy >= 0 ? 'pos' : 'neg'}`}>
                        {kpi.delta_yoy >= 0 ? <TrendingUp size={13}/> : <TrendingDown size={13}/>}
                        {Math.abs(kpi.delta_yoy).toFixed(1)}%
                      </span>
                    ) : '—'}
                  </td>
                  <td>
                    {kpi.vs_budget != null ? (
                      <span className={`budget-badge ${kpi.vs_budget > 5 ? 'over' : kpi.vs_budget < -5 ? 'under' : 'ok'}`}>
                        {kpi.vs_budget > 0 ? '+' : ''}{kpi.vs_budget.toFixed(1)}%
                      </span>
                    ) : '—'}
                  </td>
                  <td><span className="badge-dept">{kpi.department || 'Company-wide'}</span></td>
                  <td><span className="source-tag">{kpi.source || 'Manual'}</span></td>
                  <td>
                    <div className="confidence-bar">
                      <div className="confidence-fill" style={{ width: `${(kpi.confidence || 0) * 100}%` }} />
                    </div>
                  </td>
                  <td><ChevronRight size={14} className="row-arrow" /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {filtered.length === 0 && (
            <div className="empty-table">No metrics match your filters.</div>
          )}
        </div>
      )}
    </div>
  );
}
