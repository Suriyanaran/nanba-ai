import React, { useState, useEffect } from 'react';
import { api } from '../api/client';

export default function StaffQueuePage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [resolvingId, setResolvingId] = useState(null);
  const [outcomeNotes, setOutcomeNotes] = useState('');
  const [actionMessage, setActionMessage] = useState('');

  const loadQueue = async () => {
    try {
      setLoading(true);
      const data = await api.getStaffQueue();
      setSummary(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQueue();
  }, []);

  const handleAcknowledge = async (id) => {
    try {
      await api.acknowledgeRiskEvent(id);
      setActionMessage(`✓ Incident #${id} acknowledged.`);
      await loadQueue();
      setTimeout(() => setActionMessage(''), 4000);
    } catch (err) {
      alert(err.message || 'Error acknowledging incident');
    }
  };

  const handleResolve = async (id) => {
    if (!outcomeNotes.trim()) {
      alert('Please enter an outcome summary before resolving.');
      return;
    }
    try {
      await api.resolveRiskEvent(id, outcomeNotes.trim());
      setActionMessage(`✓ Incident #${id} resolved with documented notes.`);
      setResolvingId(null);
      setOutcomeNotes('');
      await loadQueue();
      setTimeout(() => setActionMessage(''), 4000);
    } catch (err) {
      alert(err.message || 'Error resolving incident');
    }
  };

  return (
    <div className="page-container staff-queue-page">
      <div className="page-header">
        <h2>Counselor & Staff Triage Desk</h2>
        <p>Monitor escalations, review safety risk incidents, and track student grievances.</p>
      </div>

      {actionMessage && (
        <div className="notification-toast">
          {actionMessage}
        </div>
      )}

      {loading ? (
        <p className="loading-text">Loading triage queue...</p>
      ) : !summary ? (
        <div className="empty-state">
          <p>Unable to load staff queue. Ensure you are signed in with counselor permissions.</p>
        </div>
      ) : (
        <>
          {/* Summary Stat Cards */}
          <div className="stats-grid">
            <div className="stat-card pending">
              <span className="stat-num">{summary.pending_escalations}</span>
              <span className="stat-label">Pending Escalations</span>
            </div>
            <div className="stat-card active-risk">
              <span className="stat-num">{summary.active_risk_events}</span>
              <span className="stat-label">Active Safety Events</span>
            </div>
            <div className="stat-card complaints">
              <span className="stat-num">{summary.open_complaints}</span>
              <span className="stat-label">Open Grievances</span>
            </div>
          </div>

          {/* Active Risk Incidents Table */}
          <div className="queue-section">
            <h3>Active Safety Risk Incidents</h3>
            <p className="subtext">Time-bound safety events. Student contact numbers are masked for privacy.</p>

            {summary.recent_risk_events.length === 0 ? (
              <p className="clean-queue">No unresolved risk incidents in the queue.</p>
            ) : (
              <div className="incidents-list">
                {summary.recent_risk_events.map(ev => (
                  <div key={ev.id} className={`incident-card risk-${ev.risk_level}`}>
                    <div className="incident-header">
                      <div>
                        <strong>Case #{ev.id}</strong> — <span className="risk-tag">{ev.risk_level.toUpperCase()}</span>
                        <span className="trigger-tag">Trigger: {ev.trigger_type}</span>
                      </div>
                      <span className={`status-pill status-${ev.status}`}>{ev.status}</span>
                    </div>

                    <div className="incident-details">
                      <div><span>Student Contact:</span> {ev.masked_user_phone || '******'}</div>
                      <div><span>Action Taken:</span> {ev.action_taken}</div>
                      <div><span>Logged At:</span> {new Date(ev.created_at).toLocaleString()}</div>
                    </div>

                    <div className="incident-actions">
                      {ev.status === 'active' && (
                        <button 
                          className="ack-btn"
                          onClick={() => handleAcknowledge(ev.id)}
                        >
                          Acknowledge Receipt
                        </button>
                      )}

                      {resolvingId === ev.id ? (
                        <div className="resolve-form">
                          <input 
                            type="text" 
                            placeholder="Enter resolution notes / outcome summary..."
                            value={outcomeNotes}
                            onChange={(e) => setOutcomeNotes(e.target.value)}
                          />
                          <button className="confirm-resolve-btn" onClick={() => handleResolve(ev.id)}>
                            Submit Outcome
                          </button>
                          <button className="cancel-btn" onClick={() => setResolvingId(null)}>
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button 
                          className="resolve-btn"
                          onClick={() => setResolvingId(ev.id)}
                        >
                          Document Outcome & Resolve
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Urgent Grievances Section */}
          <div className="queue-section">
            <h3>Urgent Grievance Desk</h3>
            {summary.urgent_complaints.length === 0 ? (
              <p className="clean-queue">No active grievances pending review.</p>
            ) : (
              <div className="grievances-list">
                {summary.urgent_complaints.map(c => (
                  <div key={c.id} className="grievance-row">
                    <div>
                      <strong>Ticket #{c.id}</strong> — {c.category}
                      {c.immediate_danger && <span className="danger-tag">🚨 Immediate Danger</span>}
                      <p className="grievance-snippet">{c.description}</p>
                    </div>
                    <span className="date-tag">{new Date(c.created_at).toLocaleDateString()}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
