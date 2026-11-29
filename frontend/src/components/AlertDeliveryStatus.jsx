import React, { useState, useEffect } from 'react';
import { api } from '../api/client';

/**
 * AlertDeliveryStatus
 * Shows pending, sent, delivered, failed, or unknown status accurately.
 * Clearly distinguishes mock simulation mode from live carrier delivery.
 * Includes critical mental health safety reminders.
 */
export default function AlertDeliveryStatus({ initialDispatch, onClose }) {
  const [statusData, setStatusData] = useState(initialDispatch);
  const [isPolling, setIsPolling] = useState(false);

  useEffect(() => {
    if (!statusData?.dispatch_id) return;

    // If already in final state, don't poll
    if (['delivered', 'failed'].includes(statusData.delivery_status)) {
      return;
    }

    setIsPolling(true);
    const interval = setInterval(async () => {
      try {
        const update = await api.getSupportAlertStatus(statusData.dispatch_id);
        setStatusData(prev => ({
          ...prev,
          delivery_status: update.delivery_status,
          is_mock: update.is_mock,
          recipient_masked: update.recipient_masked,
          provider_message_id: update.provider_message_id,
          error_message: update.error_message,
          delivered_at: update.delivered_at,
          updated_at: update.updated_at,
        }));

        if (['delivered', 'failed'].includes(update.delivery_status)) {
          clearInterval(interval);
          setIsPolling(false);
        }
      } catch (err) {
        console.error("Status polling error:", err);
      }
    }, 2500);

    const timeout = setTimeout(() => {
      clearInterval(interval);
      setIsPolling(false);
    }, 30000);

    return () => {
      clearInterval(interval);
      clearTimeout(timeout);
    };
  }, [statusData?.dispatch_id, statusData?.delivery_status]);

  const getStatusBadge = (status) => {
    switch (status) {
      case 'delivered':
        return <span className="status-badge delivered">✓ Delivered</span>;
      case 'sent':
        return <span className="status-badge sent">📤 Sent</span>;
      case 'accepted_by_provider':
        return <span className="status-badge accepted">⏳ Accepted by Provider</span>;
      case 'pending':
        return <span className="status-badge pending">⏳ Queued</span>;
      case 'unknown':
        return <span className="status-badge unknown">⚠️ Status Ambiguous</span>;
      case 'failed':
        return <span className="status-badge failed">✕ Delivery Failed</span>;
      default:
        return <span className="status-badge">{status}</span>;
    }
  };

  return (
    <div className="alert-delivery-status-modal" role="dialog" aria-labelledby="status-title" aria-modal="true">
      <div className="alert-delivery-status-card">
        <div className="status-header">
          <div>
            <span className="step-tag">Check-In Outreach Dispatched</span>
            <h3 id="status-title">Alert Delivery Status</h3>
          </div>
          <button 
            type="button" 
            className="selector-close-btn"
            onClick={onClose}
            aria-label="Close delivery status"
          >
            ✕
          </button>
        </div>

        {/* Mock vs Real Gateway Banner */}
        {statusData?.is_mock ? (
          <div className="mock-simulation-banner">
            <span className="mock-icon">🧪</span>
            <div>
              <strong>Simulation Mode (Development Active):</strong>
              <p>Message logged to local console. Carrier SMS not charged or dispatched.</p>
            </div>
          </div>
        ) : (
          <div className="live-carrier-banner">
            <span className="carrier-icon">📡</span>
            <div>
              <strong>Live Carrier Delivery:</strong>
              <p>Dispatched through Twilio SMS Gateway to mobile network.</p>
            </div>
          </div>
        )}

        {/* Status Timeline / Card */}
        <div className="dispatch-summary-box">
          <div className="status-row">
            <span className="meta-label">Current Status:</span>
            <div className="meta-value status-indicator-group">
              {getStatusBadge(statusData?.delivery_status)}
              {isPolling && <span className="status-pulse-dot" title="Checking delivery updates..."></span>}
            </div>
          </div>

          <div className="status-row">
            <span className="meta-label">Recipient:</span>
            <span className="meta-value">
              {statusData?.recipient_name} ({statusData?.recipient_masked})
            </span>
          </div>

          <div className="status-row">
            <span className="meta-label">Provider Reference:</span>
            <span className="meta-value mono-text">
              {statusData?.provider_message_id || statusData?.provider_name || 'N/A'}
            </span>
          </div>

          <div className="status-message-preview">
            <span className="meta-label">Exact Message Dispatched:</span>
            <p className="dispatched-text-quote">"{statusData?.exact_message}"</p>
          </div>

          {statusData?.error_message && (
            <div className="error-diagnostic-box">
              <strong>Error Details:</strong>
              <p>{statusData.error_message}</p>
              <small>Nanba does not automatically message another contact without your explicit permission.</small>
            </div>
          )}
        </div>

        {/* Safety Disclaimer Banner */}
        <div className="emergency-reminder-banner">
          <div className="reminder-header">
            <span className="alert-icon">⚠️</span>
            <strong>Crucial Wellbeing Reminder</strong>
          </div>
          <p>
            A delivered SMS does not mean your contact is immediately available, nor is it proof you are safe. 
            If you need urgent human support right now, please reach out directly:
          </p>
          <div className="quick-call-pills">
            <a href="tel:14416" className="quick-call-btn">
              📞 Tele-MANAS: 14416 (24/7 Toll-Free)
            </a>
            <a href="tel:112" className="quick-call-btn emergency">
              🚨 Emergency: 112
            </a>
          </div>
        </div>

        <div className="status-footer">
          <button
            type="button"
            className="btn-primary-close"
            onClick={onClose}
          >
            Done & Return to Chat
          </button>
        </div>
      </div>
    </div>
  );
}
