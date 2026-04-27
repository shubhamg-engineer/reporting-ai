import React, { useState, useEffect } from 'react';
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend, PieChart, Pie, Cell
} from 'recharts';
import { Building2, TrendingUp, TrendingDown, RefreshCw } from 'lucide-react';
import './DepartmentAnalytics.css';

const API = 'http://localhost:8000/api/v1';

const DEPT_COLORS = {
  Sales:     '#3b82f6',
  Marketing: '#a855f7',
  Operations:'#f97316',
};
const PIE_COLORS = ['#3b82f6','#a855f7','#f97316','#10b981','#f59e0b'];

const formatVal = (val, unit) => {
  if (unit === 'USD') {
    if (Math.abs(val) >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
    if (Math.abs(val) >= 1_000)     return `$${(val / 1_000).toFixed(1)}K`;
    return `$${val}`;
  }
  if (unit === '%')     return `${Number(val).toFixed(2)}%`;
  if (unit === 'Count') return Number(val).toLocaleString();
  return Number(val).toFixed(2);
};

const DEPARTMENTS = ['Sales', 'Marketing', 'Operations'];

// Key spend metrics per dept
const SPEND_METRICS = {
  Sales:     'Sales Spend',
  Marketing: 'Marketing Spend',
  Operations:'Operations Cost',
};

export default function DepartmentAnalytics() {
  const [activeDept,  setActiveDept]  = useState('Sales');
  const [deptKpis,    setDeptKpis]    = useState([]);
  const [spendTrend,  setSpendTrend]  = useState([]);
  const [deptSummary, setDeptSummary] = useState([]);  // cross-dept spend comparison
  const [loading,     setLoading]     = useState(true);
  const [refreshing,  setRefreshing]  = useState(false);

  const fetchDeptData = async (dept) => {
    setLoading(true);
    try {
      // Dept KPI snapshot
      const res = await fetch(`${API}/kpi/department/${encodeURIComponent(dept)}`);
      const raw = await res.json();

      // Deduplicate to latest per metric
      const seen = {};
      raw.forEach(k => { if (!seen[k.metric_name]) seen[k.metric_name] = k; });
      setDeptKpis(Object.values(seen));

      // Spend trend for this dept
      const spendMetric = SPEND_METRICS[dept] || `${dept} Spend`;
      const trendRes = await fetch(`${API}/kpi/trend?metric=${encodeURIComponent(spendMetric)}&window=30d`);
      const trendData = await trendRes.json();
      setSpendTrend(trendData.points.map(p => ({
        date:  new Date(p.timestamp).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
        spend: p.value,
        budget: p.vs_budget != null ? p.value / (1 + p.vs_budget / 100) : null,
      })));

      // Cross-dept comparison — latest spend per dept
      if (deptSummary.length === 0) {
        const summaries = await Promise.all(
          DEPARTMENTS.map(async d => {
            const r = await fetch(`${API}/kpi/department/${encodeURIComponent(d)}`);
            const data = await r.json();
            const latest = {};
            data.forEach(k => { if (!latest[k.metric_name]) latest[k.metric_name] = k; });
            const spendKey = SPEND_METRICS[d];
            const spendKpi = latest[spendKey];
            return {
              dept:   d,
              spend:  spendKpi?.value ?? 0,
              budget: spendKpi?.metadata_json?.budget ?? 0,
              variance: spendKpi?.vs_budget ?? 0,
            };
          })
        );
        setDeptSummary(summaries);
      }
    } catch (err) {
      console.error('Dept fetch failed:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => { fetchDeptData(activeDept); }, [activeDept]);

  const handleRefresh = () => { setRefreshing(true); fetchDeptData(activeDept); };

  const color = DEPT_COLORS[activeDept] || '#3b82f6';

  return (
    <div className="dept-container">
      {/* Header */}
      <div className="dept-header">
        <div>
          <h1><Building2 size={22} style={{ verticalAlign: 'middle', marginRight: 8 }} />Department Analytics</h1>
          <p>Drill into Sales, Marketing, and Operations performance</p>
        </div>
        <button className="secondary-btn" onClick={handleRefresh} disabled={refreshing}>
          <RefreshCw size={16} className={refreshing ? 'spin' : ''} />
          Refresh
        </button>
      </div>

      {/* Dept tabs */}
      <div className="dept-selector">
        {DEPARTMENTS.map(d => (
          <button key={d}
            className={`dept-btn ${activeDept === d ? 'active' : ''}`}
            style={{ '--dept-color': DEPT_COLORS[d] }}
            onClick={() => setActiveDept(d)}>
            {d}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="loading-state">Loading {activeDept} data…</div>
      ) : (
        <>
          {/* KPI cards for this dept */}
          <div className="dept-kpi-grid">
            {deptKpis.map(k => (
              <div key={k.id} className="dept-kpi-card glass" style={{ borderTopColor: color }}>
                <p className="dkpi-label">{k.metric_name}</p>
                <p className="dkpi-value" style={{ color }}>{formatVal(k.value, k.unit)}</p>
                <div className="dkpi-footer">
                  {k.delta_mom != null && (
                    <span className={`dkpi-delta ${k.delta_mom >= 0 ? 'pos' : 'neg'}`}>
                      {k.delta_mom >= 0 ? <TrendingUp size={12}/> : <TrendingDown size={12}/>}
                      {Math.abs(k.delta_mom).toFixed(1)}% MoM
                    </span>
                  )}
                  {k.vs_budget != null && (
                    <span className={`dkpi-budget ${k.vs_budget > 0 ? 'over' : 'under'}`}>
                      {k.vs_budget > 0 ? '+' : ''}{k.vs_budget.toFixed(1)}% budget
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* Spend trend chart */}
          <div className="dept-charts-row">
            <div className="dept-chart-card glass">
              <h3>{activeDept} Spend — 30-Day Trend</h3>
              <div className="dept-chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={spendTrend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 10 }} interval={5} />
                    <YAxis stroke="#64748b" tick={{ fontSize: 10 }}
                      tickFormatter={v => `$${(v/1e6).toFixed(2)}M`} />
                    <Tooltip
                      contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 10 }}
                      formatter={v => [`$${(v/1000).toFixed(0)}K`]}
                    />
                    <Legend />
                    <Line type="monotone" dataKey="spend" name="Actual Spend"
                      stroke={color} strokeWidth={2.5} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Cross-dept spend comparison */}
            {deptSummary.length > 0 && (
              <div className="dept-chart-card glass">
                <h3>Dept Spend Comparison</h3>
                <div className="dept-chart-wrap">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={deptSummary} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                      <XAxis type="number" stroke="#64748b" tick={{ fontSize: 10 }}
                        tickFormatter={v => `$${(v/1e6).toFixed(1)}M`} />
                      <YAxis type="category" dataKey="dept" stroke="#64748b" tick={{ fontSize: 11 }} width={80} />
                      <Tooltip
                        contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 10 }}
                        formatter={(v, name) => [`$${(v/1000).toFixed(0)}K`, name]}
                      />
                      <Legend />
                      <Bar dataKey="budget" name="Budget" fill="#334155" radius={[0,4,4,0]}>
                        {deptSummary.map((_, i) => <Cell key={i} fill="#334155" />)}
                      </Bar>
                      <Bar dataKey="spend" name="Actual" radius={[0,4,4,0]}>
                        {deptSummary.map((d, i) => (
                          <Cell key={i} fill={DEPT_COLORS[d.dept] || PIE_COLORS[i]} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>

          {/* KPI detail table */}
          <div className="dept-table-card glass">
            <h3>{activeDept} — All Metrics</h3>
            <div className="dept-table-wrap">
              <table className="dept-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Current Value</th>
                    <th>MoM</th>
                    <th>YoY</th>
                    <th>vs Budget</th>
                    <th>Source</th>
                  </tr>
                </thead>
                <tbody>
                  {deptKpis.map(k => (
                    <tr key={k.id}>
                      <td className="dt-metric">{k.metric_name}</td>
                      <td className="dt-value">{formatVal(k.value, k.unit)}</td>
                      <td>
                        {k.delta_mom != null ? (
                          <span className={`inline-delta ${k.delta_mom >= 0 ? 'pos' : 'neg'}`}>
                            {k.delta_mom >= 0 ? <TrendingUp size={12}/> : <TrendingDown size={12}/>}
                            {Math.abs(k.delta_mom).toFixed(1)}%
                          </span>
                        ) : '—'}
                      </td>
                      <td>
                        {k.delta_yoy != null ? (
                          <span className={`inline-delta ${k.delta_yoy >= 0 ? 'pos' : 'neg'}`}>
                            {k.delta_yoy >= 0 ? <TrendingUp size={12}/> : <TrendingDown size={12}/>}
                            {Math.abs(k.delta_yoy).toFixed(1)}%
                          </span>
                        ) : '—'}
                      </td>
                      <td>
                        {k.vs_budget != null ? (
                          <span className={`bgt-badge ${k.vs_budget > 5 ? 'over' : k.vs_budget < -5 ? 'under' : 'ok'}`}>
                            {k.vs_budget > 0 ? '+' : ''}{k.vs_budget.toFixed(1)}%
                          </span>
                        ) : '—'}
                      </td>
                      <td><span className="source-chip">{k.source || 'ERP'}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
