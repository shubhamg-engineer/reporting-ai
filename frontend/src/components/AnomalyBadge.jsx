import React from 'react';
import './AnomalyBadge.css';

export default function AnomalyBadge({ severity }) {
  const normalizedSeverity = severity?.toLowerCase() || 'info';
  
  return (
    <span className={`anomaly-badge ${normalizedSeverity}`}>
      {severity}
    </span>
  );
}
