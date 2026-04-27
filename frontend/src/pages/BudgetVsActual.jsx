import React, { useState, useEffect } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend, Cell
} from 'recharts';
import { RefreshCw, TrendingUp, TrendingDown, CheckCircle, AlertTriangle } from 'lucide-react';
import './BudgetVsActual.css';

const API = 'http://localhost:8000/api/v1';

const formatVal = (val, unit) => {
  if (!unit || unit === 'USD') {
    if (Math.abs(val) >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
    if (Math.abs(val) >= 1_000)     return `$${(val / 1_000).toFixed(1)}K`;
    return `$${val}`;
  }
  if (unit === '%') return `${Number(val).toFixed(2)}%`;
  if (unit === 'Months') return `${Number(val).toFixed(1)} mo`;
  return Number(val).toFixed(2);
};

const getVarianceColor = (pct) => {
  if (pct == null) return '#64748b';
  if (pct > 10)  return '#ef4444';
  if (pct > 0)   return '#f59e0b';
  if (pct < -10) return '#10b981';
  return '#10b981';
};

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bva-tooltip">
      <p className="bva-tt-label">{label}</p>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.color }}>
          {p.name}: {formatVal(p.value, p.payload.unit)}
        </p>
      ))}
    </div>
  );
};

export default function BudgetVsActual() {
  const [data,     setData]     = useState([]);
  const [loading,  setLoading]  = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [selectedDept, setSelectedDept] = useState('All');
  const [depts, setDepts] = useState(['All']);

  const fetchData = async () => {
    try {
      const res = await fetch(`${API}/kpi/budget-vs-actual`);
      const raw = await res.json();
      setData(raw);

      // Extract unique departments
      const uniqueDepts = ['All', ...new Set(raw.map(k => k.department).filter(Boolean))];
      setDepts(uniqueDepts);
    } catch (err) {
      console.error('BudgetVsActual fetch failed:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    await fetch(`${API}/kpi/refresh`, { method: 'POST' });
    await fetchData();
  };

  // Filter and prepare chart data
  const filtered = data.filter(k => selectedDept === 'All' || k.department === selectedDept);

  // Build chart-ready rows with budget derived from metadata
  const chartRows = filtered
    .filter(k => k.vs_budget != null && k.metadata_json?.budget)
    .map(k => {
      const budget = k.metadata_json.budget;
      const actual = k.value;
      return {
        name:     k.metric_name.length > 18 ? k.metric_name.slice(0, 18) + '…' : k.metric_name,
        fullName: k.metric_name,
        actual,
        budget,
        variance: k.vs_budget,
        unit:     k.unit,
        dept:     k.department,
      };
    })
    .slice(0, 16);  // cap at 16 for readability

  // Summary stats
  const overBudget  = filtered.filter(k => k.vs_budget > 5).length;
  const underBudget = filtered.filter(k => k.vs_budget < -5).length;
  const onTarget    = filtered.filter(k => k.vs_budget != null && Math.abs(k.vs_budget) <= 5).length;

  return (
    <div className="bva-container">
      {/* Header */}
      <div className="bva-header">
        <div>
          <h1>Budget vs Actual</h1>
          <p>Variance analysis across all cost centres and KPIs</p>
        </div>
        <button className="primary-btn" onClick={handleRefresh} disabled={refreshing}>
          <RefreshCw size={16} className={refreshing ? 'spin' : ''} />
          Refresh
        </button>
      </div>

      {/* Summary Pills */}
      <div className="bva-summary-pills">
        <div className="summary-pill pill-danger">
          <AlertTriangle size={18} />
          <div><strong>{overBudget}</strong><span>Over Budget</span></div>
        </div>
        <div className="summary-pill pill-success">
          <CheckCircle size={18} />
          <div><strong>{underBudget}</strong><span>Under Budget</span></div>
        </div>
        <div className="summary-pill pill-neutral">
          <TrendingUp size={18} />
          <div><strong>{onTarget}</strong><span>On Target (±5%)</span></div>
        </div>
        <div className="summary-pill pill-total">
          <div><strong>{filtered.length}</strong><span>Total Metrics</span></div>
        </div>
      </div>

      {/* Dept filter */}
      <div className="dept-tabs">
        {depts.map(d => (
          <button key={d} className={`dept-tab ${selectedDept === d ? 'active' : ''}`}
            onClick={() => setSelectedDept(d)}>{d}</button>
        ))}
      </div>

      {loading ? (
        <div className="loading-state">Loading budget data…</div>
      ) : (
        <>
          {/* Main bar chart */}
          {chartRows.length > 0 && (
            <div className="bva-chart-card glass">
              <h3>Actual vs Budget — {selectedDept}</h3>
              <div className="bva-chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartRows} margin={{ top: 10, right: 20, left: 10, bottom: 60 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis dataKey="name" stroke="#64748b" tick={{ fontSize: 10 }}
                      angle={-30} textAnchor="end" interval={0} />
                    <YAxis stroke="#64748b" tick={{ fontSize: 11 }}
                      tickFormatter={v => `$${(v/1e6).toFixed(1)}M`} />
                    <Tooltip content={<CustomTooltip />} />
                    <Legend wrapperStyle={{ paddingTop: '1rem' }} />
                    <Bar dataKey="budget" name="Budget" fill="#334155" radius={[4,4,0,0]} />
                    <Bar dataKey="actual" name="Actual" radius={[4,4,0,0]}>
                      {chartRows.map((row, i) => (
                        <Cell key={i} fill={getVarianceColor(row.variance)} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Variance table */}
          <div className="bva-table-card glass">
            <h3>Variance Detail</h3>
            <div className="bva-table-wrap">
              <table className="bva-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Dept</th>
                    <th>Actual</th>
                    <th>Budget</th>
                    <th>Variance %</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered
                    .filter(k => k.vs_budget != null)
                    .sort((a, b) => Math.abs(b.vs_budget) - Math.abs(a.vs_budget))
                    .map(k => {
                      const budget = k.metadata_json?.budget;
                      const vPct   = k.vs_budget;
                      const status = vPct > 10 ? 'over' : vPct < -10 ? 'under' : 'ok';
                      return (
                        <tr key={k.id}>
                          <td className="metric-name-cell">{k.metric_name}</td>
                          <td><span className="dept-badge">{k.department}</span></td>
                          <td className="val-cell">{formatVal(k.value, k.unit)}</td>
                          <td className="val-cell muted">{budget ? formatVal(budget, k.unit) : '—'}</td>
                          <td>
                            <span className={`var-badge var-${status}`}>
                              {vPct > 0 ? '+' : ''}{vPct.toFixed(1)}%
                            </span>
                          </td>
                          <td>
                            {status === 'over'  && <span className="status-chip chip-over"><AlertTriangle size={12}/>Over</span>}
                            {status === 'under' && <span className="status-chip chip-under"><TrendingDown size={12}/>Under</span>}
                            {status === 'ok'    && <span className="status-chip chip-ok"><CheckCircle size={12}/>On Target</span>}
                          </td>
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
