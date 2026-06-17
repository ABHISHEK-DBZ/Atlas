import { useState, useEffect, useRef, useCallback } from 'react';

const WS_URL = 'ws://localhost:8000/ws/live';

export function useLiveSocket() {
  const [connected, setConnected] = useState(false);
  const [networkState, setNetworkState] = useState(null);
  const [disruptions, setDisruptions] = useState([]);
  const [plans, setPlans] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [negotiationTurns, setNegotiationTurns] = useState([]);
  const [metrics, setMetrics] = useState({
    disruptions_handled: 0,
    avg_resolution_ticks: 0,
    delay_minutes_saved_vs_baseline: 0,
    conflicts_resolved_via_negotiation: 0,
  });
  const [events, setEvents] = useState([]);

  const wsRef = useRef(null);

  useEffect(() => {
    function connect() {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        // Send periodic pings to keep connection alive
        ws._pingInterval = setInterval(() => {
          try { ws.send('ping'); } catch(e) {}
        }, 15000);
      };

      ws.onmessage = (msg) => {
        try {
          const data = JSON.parse(msg.data);
          handleMessage(data);
        } catch (e) {
          // Ignore non-JSON messages (pings etc)
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (ws._pingInterval) clearInterval(ws._pingInterval);
        // Auto-reconnect after 3s
        setTimeout(connect, 3000);
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();

    return () => {
      if (wsRef.current) {
        if (wsRef.current._pingInterval) clearInterval(wsRef.current._pingInterval);
        wsRef.current.close();
      }
    };
  }, []);

  const handleMessage = useCallback((data) => {
    const { type, payload } = data;

    switch (type) {
      case 'state_tick':
        setNetworkState(payload);
        break;

      case 'disruption_detected':
        setDisruptions((prev) => [payload, ...prev]);
        setEvents((prev) => [
          {
            id: payload.id,
            type: 'disruption',
            timestamp: Date.now(),
            data: payload,
          },
          ...prev,
        ]);
        break;

      case 'plan_generated':
        setPlans((prev) => [...prev, payload]);
        break;

      case 'negotiation_turn':
        setNegotiationTurns((prev) => [...prev, payload]);
        break;

      case 'decision_made':
        setDecisions((prev) => [payload, ...prev]);
        setEvents((prev) => [
          {
            id: payload.disruption_id + '-decision',
            type: 'decision',
            timestamp: Date.now(),
            data: payload,
          },
          ...prev,
        ]);
        break;

      case 'metrics_update':
        setMetrics(payload);
        break;

      default:
        break;
    }
  }, []);

  return {
    connected,
    networkState,
    disruptions,
    plans,
    decisions,
    negotiationTurns,
    metrics,
    events,
  };
}
