import React from 'react';

/**
 * SupportContactPrompt
 * Offers: "Would you like me to ask your trusted contact to check in?"
 * Respectful, dismissible, non-clinical.
 */
export default function SupportContactPrompt({ onChooseContact, onDismiss, promptText }) {
  return (
    <div className="support-contact-prompt-card" role="region" aria-label="Support Check-In Offer">
      <div className="prompt-header">
        <div className="prompt-icon-pill">🤝 Supportive Outreach</div>
        <button 
          type="button" 
          className="prompt-close-btn"
          onClick={onDismiss}
          title="Dismiss suggestion"
          aria-label="Dismiss check-in suggestion"
        >
          ✕
        </button>
      </div>

      <div className="prompt-content">
        <h3 className="prompt-title">
          {promptText || "Would you like me to ask your trusted contact to check in?"}
        </h3>
        <p className="prompt-desc">
          When things feel heavy, connecting with someone you trust can make a real difference. 
          Nanba can send a brief, neutral check-in request to your designated contact. 
          Nothing is ever sent without your explicit review and confirmation.
        </p>

        <div className="prompt-privacy-note">
          <span>🔒 Privacy Guarantee:</span> Your chat history, diagnoses, and personal notes are never shared.
        </div>
      </div>

      <div className="prompt-actions">
        <button
          type="button"
          className="prompt-action-primary"
          onClick={onChooseContact}
          id="btn-choose-support-contact"
        >
          Yes, Choose Contact & Preview
        </button>
        <button
          type="button"
          className="prompt-action-secondary"
          onClick={onDismiss}
          id="btn-dismiss-support-prompt"
        >
          No thanks, not right now
        </button>
      </div>
    </div>
  );
}
