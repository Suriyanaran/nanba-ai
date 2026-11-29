import React, { useState, useEffect } from 'react';
import ResourceButtons from '../components/ResourceButtons';
import { api } from '../api/client';

export default function SafetyPlanPage({ onContactSupport }) {
  const [disclosure, setDisclosure] = useState(null);

  useEffect(() => {
    api.getDisclosure().then(setDisclosure).catch(() => {});
  }, []);

  return (
    <div className="page-container safety-plan-page">
      <div className="page-header">
        <h2>Crisis Resources & Safety Plan</h2>
        <p>Immediate 24/7 helplines, safety guidance, and transparency disclosure.</p>
      </div>

      <div className="safety-section">
        <h3>Emergency & Mental Health Helplines</h3>
        <p className="section-subtitle">Toll-free, confidential, and available at all times across India:</p>
        <ResourceButtons onCallContact={onContactSupport} />
      </div>

      <div className="safety-section grounding-box">
        <h3>Calm Grounding: 4-4-4 Box Breathing</h3>
        <p>When thoughts feel overwhelming, taking control of your breath signals safety to your nervous system:</p>
        <ol className="grounding-steps">
          <li><strong>Breathe In:</strong> Inhale gently through your nose for 4 seconds.</li>
          <li><strong>Hold:</strong> Pause your breath gently for 4 seconds without straining.</li>
          <li><strong>Exhale:</strong> Slowly release all air through your mouth for 4 seconds.</li>
          <li><strong>Repeat:</strong> Do this 3 to 4 times until your pulse feels steady.</li>
        </ol>
      </div>

      {disclosure && (
        <div className="safety-section disclosure-card">
          <h3>AI Companion & Privacy Disclosure</h3>
          <p className="disclaimer-text">{disclosure.medical_disclaimer}</p>
          <div className="privacy-bullets">
            <div>
              <strong>Service Nature:</strong>
              <span> {disclosure.ai_identity}</span>
            </div>
            <div>
              <strong>Privacy & Surveillance:</strong>
              <span> {disclosure.data_privacy?.surveillance_policy}</span>
            </div>
            <div>
              <strong>Safety Escalation:</strong>
              <span> {disclosure.data_privacy?.confidentiality_bounds}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
