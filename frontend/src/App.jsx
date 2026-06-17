import { useState } from 'react';
import { useLiveSocket } from './hooks/useLiveSocket';
import NetworkView from './components/NetworkView';
import ReasoningStream from './components/ReasoningStream';
import MetricsBar from './components/MetricsBar';
import './App.css';

const API_BASE = 'http://localhost:8000';

function App() {
  const {
    connected,
    networkState,
    disruptions,
    decisions,
    negotiationTurns,
    metrics,
    events,
  } = useLiveSocket();

  const [injecting, setInjecting] = useState(false);

  const injectDisruption = async (type, severity = 'medium') => {
    setInjecting(true);
    try {
      const targetRoutes = networkState?.routes || [];
      const targetRoute = targetRoutes.length > 0
        ? targetRoutes[Math.floor(Math.random() * targetRoutes.length)].id
        : 'R1';

      await fetch(`${API_BASE}/disruptions/inject`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          type,
          target_route: targetRoute,
          severity,
        }),
      });
    } catch (e) {
      console.error('Failed to inject disruption:', e);
    }
    setInjecting(false);
  };

  const demoSequence = async () => {
    // Inject 3 disruptions with timing to trigger negotiation
    await injectDisruption('capacity_breach', 'high');
    await new Promise((r) => setTimeout(r, 4000));
    await injectDisruption('route_blocked', 'medium');
    await new Promise((r) => setTimeout(r, 4000));
    await injectDisruption('demand_spike', 'high');
  };

  return (
    <div className="app-container">
      {/* Top bar */}
      <header className="top-bar">
        <div className="logo">
          <span className="logo-icon">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="#00D9C0" strokeWidth="2">
              <circle cx="12" cy="12" r="8" />
              <path d="M12 4v16M4 12h16" />
              <circle cx="12" cy="12" r="2" fill="#00D9C0" />
            </svg>
          </span>
          <span className="logo-text">ATLAS</span>
        </div>
        <div className="status-bar">
          <div className={`connection-status ${connected ? 'connected' : 'disconnected'}`}>
            <span className="status-dot" />
            {connected ? 'LIVE' : 'RECONNECTING...'}
          </div>
          <div className="tick-display">
            TICK {networkState?.tick || 0}
          </div>
        </div>
      </header>

      {/* Main layout */}
      <main className="main-layout">
        {/* Network View — left, largest */}
        <section className="network-panel">
          <div className="panel-header">
            <div className="panel-title">NETWORK VIEW</div>
            <div className="panel-controls">
              <button
                className="control-btn inject-btn"
                onClick={() => injectDisruption('capacity_breach', 'high')}
                disabled={injecting}
                title="Inject capacity breach"
              >
                ⚡ Inject
              </button>
              <button
                className="control-btn demo-btn"
                onClick={demoSequence}
                disabled={injecting}
                title="Run demo sequence"
              >
                ▶ Demo
              </button>
            </div>
          </div>
          <div className="network-container">
            <NetworkView
              state={networkState}
              disruptions={Object.values(
                disruptions.reduce((acc, d) => {
                  if (d.status !== 'resolved') acc[d.id] = d;
                  return acc;
                }, {})
              )}
            />
          </div>
        </section>

        {/* Reasoning Stream — right */}
        <section className="reasoning-panel">
          <ReasoningStream
            decisions={decisions}
            negotiationTurns={negotiationTurns}
            events={events}
          />
        </section>
      </main>

      {/* Metrics Bar — bottom */}
      <footer className="bottom-bar">
        <MetricsBar metrics={metrics} />
      </footer>
    </div>
  );
}

export default App;
