import React, { useState, useEffect, useCallback } from 'react';
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend
} from 'recharts';
import {
  TrendingUp, TrendingDown, DollarSign, Activity, Clock,
  AlertTriangle, Target, Users, ShoppingCart, RefreshCw, Zap
} from 'lucide-react';
import './Dashboard.css';

const API = 'http://localhost:8000/api/v1';

const formatVal = (val, unit) => {
  if (unit === 'USD') {
    if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
    if (val >= 1_000)     return `$${(val / 1_000).toFixed(1)}K`;
    return `$${val}`;
  }
  if (unit === '%')      return `${Number(val).toFixed(2)}%`;
  if (unit === 'Months') return `${Number(val).toFixed(1)} mo`;
  if (unit === 'x')      return `${Number(val).toFixed(2)}x`;
  return Number(val).toLocaleString();
};

const DeltaBadge = ({ delta }) => {
  if (delta == null) return null;
  const positive = delta >= 0;
  return (
    <span className={`delta-badge ${positive ? 'positive' : 'negative'}`}>
      {positive ? <TrendingUp size={11} /> : <TrendingDown size={11} />}
      {Math.abs(delta).toFixed(1)}%
    </span>
  );
};

const KPI_CARD_CONFIG = [
  { metric: 'Revenue',        icon: DollarSign, color: '#3b82f6', label: 'Total Revenue' },
  { metric: 'Net Profit',     icon: Activity,   color: '#10b981', label: 'Net Profit' },
  { metric: 'Expenses',       icon: ShoppingCart,color: '#f59e0b', label: 'Total Expenses' },
  { metric: 'Cash Position',  icon: Zap,        color: '#8b5cf6', label: 'Cash Position' },
  { metric: 'Gross Margin',   icon: Target,     color: '#06b6d4', label: 'Gross Margin' },
  { metric: 'EBITDA',         icon: Activity,   color: '#10b981', label: 'EBITDA' },
  { metric: 'CAC',            icon: Users,      color: '#ef4444', label: 'Cust. Acq. Cost' },
  { metric: 'LTV',            icon: TrendingUp, color: '#3b82f6', label: 'Lifetime Value' },
  { metric: 'Churn Rate',     icon: TrendingDown,color:'#ef4444', label: 'Churn Rate' },
  { metric: 'Conversion Rate',icon: Target,     color: '#f59e0b', label: 'Conversion Rate' },
  { metric: 'Burn Rate',      icon: Clock,      color: '#f97316', label: 'Burn Rate / Mo' },
  { metric: 'Runway',         icon: Clock,      color: '#10b981', label: 'Runway' },
];

export default function Dashboard() {
  const [kpiMap, setKpiMap]       = useState({});
  const [chartData, setChartData] = useState([]);
  const [burnChart, setBurnChart] = useState([]);
  const [narrative, setNarrative] = useState(null);
  const [anomalies, setAnomalies] = useState([]);
  const [loading, setLoading]     = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      // All KPI latest snapshot
      const snapRes  = await fetch(`${API}/kpi/snapshot`);
      const snapData = await snapRes.json();
      const map = {};
      snapData.forEach(k => { map[k.metric_name] = k; });
      setKpiMap(map);

      // Revenue vs EBITDA 30-day trend
      const [revH, ebitH, profH] = await Promise.all([
        fetch(`${API}/kpi/trend?metric=Revenue&window=30d`).then(r => r.json()),
        fetch(`${API}/kpi/trend?metric=EBITDA&window=30d`).then(r => r.json()),
        fetch(`${API}/kpi/trend?metric=Net+Profit&window=30d`).then(r => r.json()),
      ]);
      const combined = revH.points.map((p, i) => ({
        name:    new Date(p.timestamp).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
        revenue: p.value,
        ebitda:  ebitH.points[i]?.value ?? 0,
        profit:  profH.points[i]?.value ?? 0,
      }));
      setChartData(combined);

      // Burn vs Runway sparkline
      const burnH = await fetch(`${API}/kpi/trend?metric=Burn+Rate&window=30d`).then(r => r.json());
      setBurnChart(burnH.points.map(p => ({
        name: new Date(p.timestamp).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
        burn: p.value,
      })));

      // Narrative & anomalies
      const [narRes, anomRes] = await Promise.all([
        fetch(`${API}/narrative/latest`),
        fetch(`${API}/anomalies/active`),
      ]);
      setNarrative(await narRes.json());
      setAnomalies(await anomRes.json());
      setLastUpdated(new Date());
    } catch (err) {
      console.error('Dashboard fetch failed:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  const handleRefresh = () => { setRefreshing(true); fetchData(); };

  if (loading) {
    return (
      <div className="dashboard-loading">
        <div className="loading-spinner-lg" />
        <p>Loading financial intelligence…</p>
      </div>
    );
  }

  return (
    <div className="dashboard-container">
      {/* Header */}
      <div className="dashboard-header">
        <div>
          <h1>Financial Overview</h1>
          <p>Real-time intelligence · {lastUpdated ? lastUpdated.toLocaleTimeString() : '—'}</p>
        </div>
        <button className="secondary-btn" onClick={handleRefresh} disabled={refreshing}>
          <RefreshCw size={16} className={refreshing ? 'spin' : ''} />
          Refresh
        </button>
      </div>

      {/* 12 KPI Cards */}
      <div className="kpi-grid-12">
        {KPI_CARD_CONFIG.map(({ metric, icon: Icon, color, label }) => {
          const k = kpiMap[metric];
          return (
            <div key={metric} className="kpi-card-sm glass">
              <div className="kpi-card-sm-header">
                <span className="kpi-icon-sm" style={{ color }}><Icon size={18} /></span>
                <DeltaBadge delta={k?.delta_mom} />
              </div>
              <p className="kpi-label">{label}</p>
              <p className="kpi-value-sm">{k ? formatVal(k.value, k.unit) : '—'}</p>
              {k?.vs_budget != null && (
                <p className={`kpi-vs-budget ${k.vs_budget >= 0 ? 'over' : 'under'}`}>
                  {k.vs_budget >= 0 ? '▲' : '▼'} {Math.abs(k.vs_budget).toFixed(1)}% vs budget
                </p>
              )}
            </div>
          );
        })}
      </div>

      {/* Charts row */}
      <div className="dashboard-charts-row">
        {/* Revenue / EBITDA / Profit */}
        <div className="chart-card glass">
          <h3>Revenue · EBITDA · Net Profit <span className="chart-sub">30-day trend</span></h3>
          <div className="chart-wrap">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="name" stroke="#64748b" tick={{ fontSize: 11 }} interval={4} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} tickFormatter={v => `$${(v/1e6).toFixed(1)}M`} />
                <Tooltip
                  contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 10 }}
                  formatter={(v, name) => [`$${(v/1e6).toFixed(3)}M`, name.charAt(0).toUpperCase() + name.slice(1)]}
                />
                <Legend />
                <Line type="monotone" dataKey="revenue" stroke="#3b82f6" strokeWidth={2.5} dot={false} name="Revenue" />
                <Line type="monotone" dataKey="ebitda"  stroke="#10b981" strokeWidth={2.5} dot={false} name="EBITDA" />
                <Line type="monotone" dataKey="profit"  stroke="#a855f7" strokeWidth={2}   dot={false} name="Net Profit" strokeDasharray="4 2" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Burn Rate */}
        <div className="chart-card chart-card-sm glass">
          <h3>Burn Rate <span className="chart-sub">30-day</span></h3>
          <div className="chart-wrap">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={burnChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="name" stroke="#64748b" tick={{ fontSize: 10 }} interval={6} />
                <YAxis stroke="#64748b" tick={{ fontSize: 10 }} tickFormatter={v => `$${(v/1e6).toFixed(1)}M`} />
                <Tooltip
                  contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 10 }}
                  formatter={v => [`$${(v/1000).toFixed(0)}K`, 'Burn']}
                />
                <Bar dataKey="burn" fill="#f97316" radius={[4,4,0,0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          {/* Runway pill */}
          {kpiMap['Runway'] && (
            <div className="runway-pill">
              <Clock size={14} />
              <strong>{kpiMap['Runway'].value.toFixed(1)} mo runway</strong>
              <DeltaBadge delta={kpiMap['Runway']?.delta_mom} />
            </div>
          )}
        </div>
      </div>

      {/* Bottom row: Narrative + Anomalies */}
      <div className="dashboard-bottom-row">
        {/* AI Narrative */}
        <div className="narrative-card glass">
          <h3>AI Narrative <span className="badge-ai">Live</span></h3>
          {narrative ? (
            <>
              <p className="narrative-headline">"{narrative.headline}"</p>
              <p className="narrative-summary">{narrative.summary}</p>
              <div className="narrative-kpis">
                {narrative.kpi_narratives?.slice(0, 4).map((n, i) => (
                  <div key={i} className={`narrative-kpi-item sev-${n.severity?.toLowerCase()}`}>
                    <div className="nkpi-header">
                      <strong>{n.metric}</strong>
                      <span className={`dir-badge dir-${n.direction?.toLowerCase()}`}>{n.direction}</span>
                    </div>
                    <p>{n.why}</p>
                  </div>
                ))}
              </div>
              <div className="narrative-confidence">
                Confidence: <span className="conf-val">{((narrative.confidence || 0) * 100).toFixed(0)}%</span>
              </div>
            </>
          ) : (
            <div className="loading-state">Generating narrative…</div>
          )}
        </div>

        {/* Key Risks / Anomalies */}
        <div className="risks-card glass">
          <h3><AlertTriangle size={16} className="text-warning" /> Key Risks</h3>
          {anomalies.length === 0 ? (
            <div className="no-risks">✓ No active anomalies</div>
          ) : (
            <div className="risk-list">
              {anomalies.slice(0, 5).map(a => (
                <div key={a.id} className={`risk-item risk-${a.severity?.toLowerCase()}`}>
                  <div className="risk-header">
                    <span className={`sev-pill sev-${a.severity?.toLowerCase()}`}>{a.severity}</span>
                    <span className="risk-metric">{a.metric_name}</span>
                  </div>
                  <p>{a.description}</p>
                </div>
              ))}
            </div>
          )}

          {/* Board-level summary */}
          <div className="board-summary">
            <h4>Board-Level KPIs</h4>
            <div className="board-kpi-row">
              {['MoM Growth', 'YoY Growth', 'Burn Rate'].map(m => (
                <div key={m} className="board-kpi-cell">
                  <span className="bkpi-label">{m}</span>
                  <span className="bkpi-val">
                    {kpiMap[m] ? formatVal(kpiMap[m].value, kpiMap[m].unit) : '—'}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
