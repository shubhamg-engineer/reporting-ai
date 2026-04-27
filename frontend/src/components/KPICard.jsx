import React from 'react';
import { TrendingUp, TrendingDown, DollarSign, Activity, Clock, Percent } from 'lucide-react';
import './KPICard.css';

export default function KPICard({ title, value, unit, trend, icon: IconName }) {
  
  const getIcon = () => {
    switch (IconName) {
      case 'DollarSign': return <DollarSign className="icon positive" />;
      case 'Percent': return <Percent className="icon positive" />;
      case 'Activity': return <Activity className="icon neutral" />;
      case 'Clock': return <Clock className="icon neutral" />;
      default: return <Activity className="icon positive" />;
    }
  };

  const formatCurrency = (val) => {
    if (unit === 'USD') {
      if (val >= 1000000) return `$${(val / 1000000).toFixed(1)}M`;
      if (val >= 1000) return `$${(val / 1000).toFixed(1)}K`;
      return `$${val}`;
    }
    if (unit === '%') return `${val}%`;
    if (unit === 'Months') return `${val} Months`;
    return val;
  };

  const isPositiveTrend = trend >= 0;

  return (
    <div className="kpi-card glass">
      <div className="kpi-card-header">
        {getIcon()}
        {trend !== undefined && trend !== null && (
          <span className={`trend ${isPositiveTrend ? 'positive' : 'negative'}`}>
            {isPositiveTrend ? <TrendingUp size={16} /> : <TrendingDown size={16} />}
            {Math.abs(trend).toFixed(1)}%
          </span>
        )}
      </div>
      <h3>{title}</h3>
      <p className="value">{value !== null && value !== undefined ? formatCurrency(value) : '...'}</p>
    </div>
  );
}
