import React, { useMemo } from 'react';
import ReactFlow, {
  Background,
  Controls,
  MarkerType,
} from 'reactflow';
import 'reactflow/dist/style.css';

const COLORS = {
  idle: '#7C8BA8',
  alert: '#FF6B4A',
  resolved: '#6EE7B7',
  scanning: '#00D9C0',
};

export default function NetworkView({ state, disruptions = [] }) {
  const { nodes: flowNodes, edges: flowEdges } = useMemo(() => {
    if (!state) return { nodes: [], edges: [] };

    const disruptedNodeIds = new Set(
      disruptions.flatMap((d) => d.affected_nodes || [])
    );
    const disruptedRouteIds = new Set(
      disruptions.flatMap((d) => d.affected_routes || [])
    );

    const nodes = (state.nodes || []).map((node, i) => {
      const isDisrupted = disruptedNodeIds.has(node.id);
      const recentDisruption = disruptions.find(
        (d) => (d.affected_nodes || []).includes(node.id) && d.status === 'active'
      );

      return {
        id: node.id,
        type: 'default',
        position: getNodePosition(node.id, i, state.nodes.length),
        data: {
          label: (
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontWeight: 600, fontSize: 11 }}>{node.name}</div>
              <div style={{ fontSize: 9, color: '#7C8BA8' }}>{node.id}</div>
            </div>
          ),
        },
        style: {
          background: isDisrupted
            ? 'rgba(255, 107, 74, 0.15)'
            : 'rgba(19, 27, 44, 0.9)',
          border: `2px solid ${
            isDisrupted ? COLORS.alert : COLORS.idle
          }`,
          borderRadius: 8,
          padding: '8px 12px',
          color: '#E7ECF5',
          fontSize: 12,
          boxShadow: isDisrupted
            ? '0 0 20px rgba(255, 107, 74, 0.3)'
            : '0 0 10px rgba(0, 217, 192, 0.1)',
          animation: isDisrupted ? 'sonarPing 0.8s ease-out' : 'none',
        },
      };
    });

    const edges = (state.routes || []).map((route) => {
      const isDisrupted = disruptedRouteIds.has(route.id);
      const occ = state.occupancy?.[route.id] || 0;
      const ratio = occ / Math.max(route.capacity, 1);

      return {
        id: route.id,
        source: route.from_node,
        target: route.to_node,
        animated: isDisrupted,
        label: `${occ}/${route.capacity}`,
        style: {
          stroke: isDisrupted
            ? COLORS.alert
            : ratio > 0.7
            ? '#FFD700'
            : COLORS.idle,
          strokeWidth: isDisrupted ? 3 : 1.5 + ratio,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isDisrupted ? COLORS.alert : COLORS.idle,
        },
        labelStyle: {
          fontSize: 10,
          color: isDisrupted ? COLORS.alert : '#7C8BA8',
          fontWeight: isDisrupted ? 600 : 400,
        },
      };
    });

    return { nodes, edges };
  }, [state, disruptions]);

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      {/* Radar sweep overlay */}
      <div className="radar-sweep" />

      {!state ? (
        <div
          style={{
            height: '100%',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#7C8BA8',
            fontFamily: 'JetBrains Mono, monospace',
            fontSize: 14,
          }}
        >
          <div style={{ textAlign: 'center' }}>
            <div className="boot-text">ATLAS — network online</div>
            <div style={{ marginTop: 12, fontSize: 12, color: '#00D9C0' }}>
              Scanning network topology...
            </div>
          </div>
        </div>
      ) : (
        <ReactFlow
          nodes={flowNodes}
          edges={flowEdges}
          fitView
          attributionPosition="bottom-left"
          minZoom={0.5}
          maxZoom={2}
          nodesDraggable={false}
        >
          <Background color="#1a2338" gap={20} />
          <Controls showInteractive={false} />
        </ReactFlow>
      )}
    </div>
  );
}

function getNodePosition(id, index, total) {
  const radius = Math.min(220, 60 + index * 15);
  const angle = (2 * Math.PI * index) / total - Math.PI / 2;
  return {
    x: 400 + radius * Math.cos(angle),
    y: 300 + radius * Math.sin(angle),
  };
}
