import React, { useState } from 'react';
import ResourceButtons from './ResourceButtons';

export default function SafetyCheckIn({ onAffirmSafe, onContactSupport, resources = [] }) {
  const [answers, setAnswers] = useState({
    safeRightNow: '',
    thinkingOfHurting: '',
    haveImmediatePlan: '',
    someoneNear: '',
  });
  const [submitting, setSubmitting] = useState(false);

  const canAffirm = 
    answers.safeRightNow === 'yes' && 
    answers.thinkingOfHurting === 'no' && 
    answers.haveImmediatePlan === 'no';

  const handleConfirm = async () => {
    setSubmitting(true);
    try {
      await onAffirmSafe(answers);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="safety-checkin-card">
      <div className="checkin-header">
        <span className="shield-icon">🛡️</span>
        <div>
          <h3>Safety Check-In</h3>
          <p>Your wellbeing is our utmost concern. Please take a moment to answer these questions directly.</p>
        </div>
      </div>

      <div className="checkin-questions">
        <div className="question-item">
          <label>1. Are you in a safe physical place right now?</label>
          <div className="radio-group">
            <button 
              type="button" 
              className={`choice-btn ${answers.safeRightNow === 'yes' ? 'selected' : ''}`}
              onClick={() => setAnswers(prev => ({ ...prev, safeRightNow: 'yes' }))}
            >
              Yes, I am safe
            </button>
            <button 
              type="button" 
              className={`choice-btn ${answers.safeRightNow === 'no' ? 'selected' : ''}`}
              onClick={() => setAnswers(prev => ({ ...prev, safeRightNow: 'no' }))}
            >
              No, I am not safe
            </button>
          </div>
        </div>

        <div className="question-item">
          <label>2. Are you thinking about hurting yourself?</label>
          <div className="radio-group">
            <button 
              type="button" 
              className={`choice-btn ${answers.thinkingOfHurting === 'no' ? 'selected' : ''}`}
              onClick={() => setAnswers(prev => ({ ...prev, thinkingOfHurting: 'no' }))}
            >
              No
            </button>
            <button 
              type="button" 
              className={`choice-btn ${answers.thinkingOfHurting === 'yes' ? 'selected' : ''}`}
              onClick={() => setAnswers(prev => ({ ...prev, thinkingOfHurting: 'yes' }))}
            >
              Yes
            </button>
          </div>
        </div>

        <div className="question-item">
          <label>3. Do you have an immediate plan or danger around you?</label>
          <div className="radio-group">
            <button 
              type="button" 
              className={`choice-btn ${answers.haveImmediatePlan === 'no' ? 'selected' : ''}`}
              onClick={() => setAnswers(prev => ({ ...prev, haveImmediatePlan: 'no' }))}
            >
              No plan or danger
            </button>
            <button 
              type="button" 
              className={`choice-btn ${answers.haveImmediatePlan === 'yes' ? 'selected' : ''}`}
              onClick={() => setAnswers(prev => ({ ...prev, haveImmediatePlan: 'yes' }))}
            >
              Yes, immediate danger
            </button>
          </div>
        </div>
      </div>

      <div className="immediate-hotlines">
        <h4>Immediate Support & Helplines:</h4>
        <ResourceButtons resources={resources} onCallContact={onContactSupport} />
      </div>

      <div className="checkin-footer">
        {canAffirm ? (
          <button 
            type="button" 
            className="affirm-btn safe"
            onClick={handleConfirm}
            disabled={submitting}
          >
            {submitting ? "Confirming..." : "I confirm I am safe now"}
          </button>
        ) : (
          <p className="safety-prompt-note">
            If you are in danger or cannot confirm your physical safety, please use the helpline buttons above to call <strong>14416</strong> or <strong>112</strong> immediately.
          </p>
        )}
      </div>
    </div>
  );
}
