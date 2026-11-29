import React, { useState, useEffect } from 'react';

/**
 * MessagePreviewConfirmation
 * Displays recipient name, masked phone number, exact SMS preview text.
 * Allows student to edit the message before final explicit confirmation.
 * Enforces explicit student approval before any message is dispatched.
 */
export default function MessagePreviewConfirmation({
  previewData,
  onConfirmAlert,
  onBack,
  onCancel,
  isSubmitting,
  errorMessage,
  onUpdatePreviewText,
}) {
  const [messageText, setMessageText] = useState(previewData?.exact_message || '');
  const [hasEdited, setHasEdited] = useState(false);

  useEffect(() => {
    if (previewData?.exact_message) {
      setMessageText(previewData.exact_message);
    }
  }, [previewData]);

  const handleTextChange = (e) => {
    const newText = e.target.value.slice(0, 320);
    setMessageText(newText);
    setHasEdited(newText !== previewData?.exact_message);
  };

  const handleResetTemplate = () => {
    if (previewData?.exact_message) {
      setMessageText(previewData.exact_message);
      setHasEdited(false);
    }
  };

  const handleConfirm = () => {
    if (hasEdited && onUpdatePreviewText) {
      // Re-preview updated text first to bind cryptographic hash on server
      onUpdatePreviewText(messageText);
    } else {
      onConfirmAlert(previewData.approval_token, previewData.contact_id, messageText);
    }
  };

  return (
    <div className="preview-confirmation-modal" role="dialog" aria-labelledby="preview-title" aria-modal="true">
      <div className="preview-confirmation-card">
        {/* Header */}
        <div className="preview-header">
          <div>
            <div className="step-tag">Step 2 of 2: Approval Confirmation</div>
            <h3 id="preview-title">Review & Confirm Support Check-In</h3>
          </div>
          <button 
            type="button" 
            className="selector-close-btn"
            onClick={onCancel}
            aria-label="Cancel preview"
          >
            ✕
          </button>
        </div>

        {errorMessage && (
          <div className="inline-error-banner" role="alert">
            <span>⚠️ {errorMessage}</span>
          </div>
        )}

        {/* Recipient Details */}
        <div className="recipient-summary-box">
          <div className="recipient-avatar">
            {previewData?.recipient_name?.charAt(0) || '👤'}
          </div>
          <div className="recipient-info">
            <span className="recipient-label">Designated Recipient:</span>
            <h4 className="recipient-name">{previewData?.recipient_name}</h4>
            <span className="recipient-phone">📞 {previewData?.recipient_phone_masked}</span>
          </div>
          {previewData?.is_mock && (
            <div className="mock-mode-pill" title="In development mode, SMS dispatch is simulated locally">
              Simulation Mode
            </div>
          )}
        </div>

        {/* Message Editor */}
        <div className="message-preview-container">
          <div className="preview-label-row">
            <label htmlFor="exact-sms-textarea" className="preview-label">
              Exact SMS Preview (Editable):
            </label>
            <div className="char-counter">
              {messageText.length} / 320 characters
            </div>
          </div>

          <textarea
            id="exact-sms-textarea"
            className="sms-preview-textarea"
            rows={4}
            maxLength={320}
            value={messageText}
            onChange={handleTextChange}
            disabled={isSubmitting}
            placeholder="Type your message..."
          />

          {hasEdited && (
            <div className="edited-notice">
              <span>✏️ Custom text edited.</span>
              <button 
                type="button" 
                className="btn-reset-template"
                onClick={handleResetTemplate}
              >
                Reset to default template
              </button>
            </div>
          )}
        </div>

        {/* Privacy & Safety Bounds Card */}
        <div className="privacy-reassurance-box">
          <div className="reassurance-item">
            <span className="check-icon">🔒</span>
            <span>
              <strong>100% Private:</strong> Your private chat messages, diagnosis notes, and stress scores are NEVER included.
            </span>
          </div>
          <div className="reassurance-item">
            <span className="check-icon">🛡️</span>
            <span>
              <strong>Zero Silent Sends:</strong> Nanba will only send this exact text to {previewData?.recipient_name} after you click the button below.
            </span>
          </div>
          <div className="reassurance-item">
            <span className="check-icon">⏰</span>
            <span>
              <strong>Single-use Approval:</strong> This approval token expires in 15 minutes and cannot be reused.
            </span>
          </div>
        </div>

        {/* Action Controls */}
        <div className="preview-footer">
          <button
            type="button"
            className="btn-back"
            onClick={onBack}
            disabled={isSubmitting}
          >
            ← Choose Different Contact
          </button>

          <div className="primary-actions-cluster">
            <button
              type="button"
              className="btn-cancel"
              onClick={onCancel}
              disabled={isSubmitting}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn-send-alert"
              onClick={handleConfirm}
              disabled={isSubmitting || !messageText.trim()}
              id="btn-confirm-and-send-alert"
            >
              {isSubmitting ? (
                <>
                  <span className="btn-spinner"></span>
                  Securing & Sending...
                </>
              ) : hasEdited ? (
                "Update Approval & Send Alert"
              ) : (
                "Confirm & Send Alert"
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
