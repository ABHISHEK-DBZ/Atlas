import React, { useEffect, useRef, useState } from 'react';

function FlipDigit({ value, label, color = '#00D9C0' }) {
  const prevValue = useRef(value);
  const [animating, setAnimating] = useState(false);

  useEffect(() => {
    if (prevValue.current !== value) {
      setAnimating(true);
      const timer = setTimeout(() => {
        setAnimating(false);
        prevValue.current = value;
      }, 400);
      return () => clearTimeout(timer);
    }
  }, [value]);

  return (
    <div className="metric-item">
      <div
        className={`metric-value ${animating ? 'flip' : ''}`}
        style={{ color }}
      >
        {typeof value === 'number' ? value.toFixed(1) : value}
      </div>
      <div className="metric-label">{label}</div>
    </div>
  );
}

export default function MetricsBar({ metrics = {} }) {
  const items = [
    {
      value: metrics.disruptions_handled || 0,
      label: 'Disruptions Handled',
      color: '#6EE7B7',
    },
    {
      value: metrics.avg_resolution_ticks || 0,
      label: 'Avg Resolution (ticks)',
      color: '#00D9C0',
    },
    {
      value: metrics.delay_minutes_saved_vs_baseline || 0,
      label: 'Delay-minutes Saved',
      color: metrics.delay_minutes_saved_vs_baseline > 0 ? '#6EE7B7' : '#FF6B4A',
    },
    {
      value: metrics.conflicts_resolved_via_negotiation || 0,
      label: 'Negotiations Won',
      color: '#FFD700',
    },
  ];

  return (
    <div className="metrics-bar">
      {items.map((item) => (
        <FlipDigit
          key={item.label}
          value={item.value}
          label={item.label}
          color={item.color}
        />
      ))}
      <div className="metric-system-label">
        <span className="status-dot" /> AGENT-ACTIVE
      </div>
    </div>
  );
}
