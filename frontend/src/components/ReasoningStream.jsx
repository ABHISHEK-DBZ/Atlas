import React, { useState, useRef, useEffect } from 'react';

const TYPEWRITER_SPEED = 30; // ms per character
const MAX_TYPEWRITER_MS = 600; // cap

function typewriterText(text, onDone) {
  let i = 0;
  const result = [];
  const interval = setInterval(() => {
    if (i < text.length) {
      result.push(text[i]);
      i++;
      onDone(result.join(''));
    } else {
      clearInterval(interval);
    }
  }, Math.min(TYPEWRITER_SPEED, MAX_TYPEWRITER_MS / Math.max(text.length, 1)));
  return () => clearInterval(interval);
}

export default function ReasoningStream({ decisions = [], negotiationTurns = [], events = [] }) {
  const [expandedId, setExpandedId] = useState(null);
  const [typedTexts, setTypedTexts] = useState({});
  const streamRef = useRef(null);

  // Auto-scroll
  useEffect(() => {
    if (streamRef.current) {
      streamRef.current.scrollTop = 0;
    }
  }, [decisions.length]);

  if (decisions.length === 0) {
    return (
      <div className="reasoning-stream">
        <div className="stream-header">REASONING STREAM</div>
        <div className="stream-empty">
          <div className="boot-text" style={{ fontSize: 12 }}>
            Monitoring network — no disruptions yet.
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="reasoning-stream" ref={streamRef}>
      <div className="stream-header">REASONING STREAM</div>
      <div className="stream-list">
        {decisions.map((decision) => {
          const isExpanded = expandedId === decision.disruption_id;
          return (
            <div
              key={decision.disruption_id}
              className={`decision-card ${isExpanded ? 'expanded' : ''}`}
              onClick={() => setExpandedId(isExpanded ? null : decision.disruption_id)}
            >
              <div className="decision-header">
                <span
                  className={`severity-badge ${
                    decision.rationale_source === 'fallback' ? 'fallback' : 'normal'
                  }`}
                >
                  {decision.rationale_source === 'fallback' ? 'FALLBACK' : 'LLM'}
                </span>
                <span className="decision-tick">Tick {decision.tick}</span>
              </div>

              <div className="decision-title">{decision.final_decision}</div>

              {isExpanded && (
                <div className="decision-detail">
                  <div className="detail-section">
                    <div className="detail-label">Reasoning Steps</div>
                    <ol className="steps-list">
                      {decision.steps?.map((step, i) => (
                        <li key={i}>{step}</li>
                      ))}
                    </ol>
                  </div>

                  <div className="detail-section">
                    <div className="detail-label">Rationale</div>
                    <p className="rationale-text">{decision.rationale}</p>
                  </div>

                  {decision.negotiation && decision.negotiation.length > 0 && (
                    <div className="detail-section">
                      <div className="detail-label">Negotiation Transcript</div>
                      <div className="negotiation-view">
                        {decision.negotiation.map((turn, i) => (
                          <div
                            key={i}
                            className={`negotiation-turn ${
                              i % 2 === 0 ? 'left' : 'right'
                            }`}
                          >
                            <div className="turn-agent">{turn.agent}</div>
                            <div className="turn-proposal">{turn.proposal}</div>
                            {turn.response && (
                              <div className="turn-response">→ {turn.response}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {decision.candidates && decision.candidates.length > 0 && (
                    <div className="detail-section">
                      <div className="detail-label">Candidates Considered</div>
                      <div className="candidates-list">
                        {decision.candidates
                          .sort((a, b) => b.score - a.score)
                          .map((c, i) => (
                            <div key={c.id} className="candidate-row">
                              <span className="candidate-rank">#{i + 1}</span>
                              <span className="candidate-action">{c.action}</span>
                              <span className="candidate-score" style={{
                                color: c.score > 0.7 ? '#6EE7B7' : c.score > 0.4 ? '#FFD700' : '#FF6B4A',
                              }}>
                                {c.score.toFixed(2)}
                              </span>
                            </div>
                          ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
