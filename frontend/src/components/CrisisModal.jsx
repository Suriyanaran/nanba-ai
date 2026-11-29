import React, { useState } from 'react';
import ResourceButtons from './ResourceButtons';

export default function CrisisModal({ onAffirmSafe, onContactSupport, resources = [] }) {
  const [showExitConfirm, setShowExitConfirm] = useState(false);
  const [confirmStep, setConfirmStep] = useState(false);

  return (
    <div className="crisis-fullscreen-overlay" role="dialog" aria-modal="true">
      <div className="crisis-container">
        <div className="crisis-banner-alert">
          <span className="crisis-symbol">❤️</span>
          <div>
            <h2>Immediate Safety Support</h2>
            <p className="ai-disclaimer-pill">
              AI Companion Notice: Nanba is an artificial intelligence and cannot replace human emergency response.
            </p>
          </div>
        </div>

        <div className="crisis-body">
          <p className="crisis-message">
            We are deeply concerned about your safety right now. You matter, and you don't have to face this by yourself. 
            Trained professionals and people who care are standing by to support you.
          </p>

          <div className="crisis-actions-section">
            <h3>Contact Emergency Support Right Now (Free & 24/7):</h3>
            <ResourceButtons resources={resources} onCallContact={onContactSupport} />
          </div>

          <div className="crisis-guidance">
            <h4>Steps for right now:</h4>
            <ul>
              <li>Put distance between yourself and any dangerous items or places.</li>
              <li>Reach out to someone in your hall, hostel, or home.</li>
              <li>Stay on the line with Tele-MANAS (<strong>14416</strong>) or Emergency (<strong>112</strong>).</li>
            </ul>
          </div>
        </div>

        <div className="crisis-footer">
          {!showExitConfirm ? (
            <button 
              type="button" 
              className="exit-crisis-btn"
              onClick={() => setShowExitConfirm(true)}
            >
              I am in a safe place now
            </button>
          ) : (
            <div className="exit-confirmation-box">
              <p>Are you currently safe and with someone you trust or connected with support?</p>
              <div className="exit-buttons">
                <button 
                  type="button" 
                  className="confirm-safe-btn"
                  onClick={() => onAffirmSafe({ confirmedSafe: true })}
                >
                  Yes, I confirm I am safe
                </button>
                <button 
                  type="button" 
                  className="stay-crisis-btn"
                  onClick={() => setShowExitConfirm(false)}
                >
                  No, keep emergency options open
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
