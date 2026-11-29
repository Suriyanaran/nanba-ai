import React from 'react';

export default function CrisisBanner({ onOpenResources, onGroundingTip }) {
  return (
    <div className="distress-banner">
      <div className="banner-content">
        <span className="banner-icon">🌿</span>
        <div>
          <strong>We notice you might be having a difficult time.</strong>
          <p>You don't have to carry this alone. Would you like to reach out to a trusted contact or explore calm grounding?</p>
        </div>
      </div>
      <div className="banner-actions">
        <button onClick={onOpenResources} className="banner-btn primary">
          View Helplines & Contacts
        </button>
        {onGroundingTip && (
          <button onClick={onGroundingTip} className="banner-btn secondary">
            Breathe With Me
          </button>
        )}
      </div>
    </div>
  );
}
