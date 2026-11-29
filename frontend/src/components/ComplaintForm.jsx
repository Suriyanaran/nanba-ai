import React, { useState } from 'react';

export default function ComplaintForm({ onSubmit, isSubmitting }) {
  const [category, setCategory] = useState('mental_health');
  const [description, setDescription] = useState('');
  const [confidentialityRequested, setConfidentialityRequested] = useState(true);
  const [immediateDanger, setImmediateDanger] = useState(false);
  const [submittedId, setSubmittedId] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!description.trim() || description.trim().length < 5) return;

    const res = await onSubmit({
      category,
      description: description.trim(),
      confidentiality_requested: confidentialityRequested,
      immediate_danger: immediateDanger,
    });

    if (res && res.id) {
      setSubmittedId(res.id);
      setDescription('');
    }
  };

  if (submittedId) {
    return (
      <div className="complaint-success-card">
        <div className="success-icon">✓</div>
        <h3>Grievance Submitted Confidentially</h3>
        <p>Reference Ticket ID: <strong>#{submittedId}</strong></p>
        <p className="privacy-reassurance">
          Your report has been logged securely. Staff triage reviews grievances with strict confidentiality protocols.
        </p>
        <button 
          type="button" 
          className="submit-new-btn"
          onClick={() => setSubmittedId(null)}
        >
          Submit Another Report
        </button>
      </div>
    );
  }

  return (
    <form className="complaint-form" onSubmit={handleSubmit}>
      <div className="form-group">
        <label htmlFor="category">Category</label>
        <select 
          id="category" 
          value={category} 
          onChange={(e) => setCategory(e.target.value)}
          required
        >
          <option value="mental_health">Mental Health & Distress</option>
          <option value="harassment">Harassment / Bullying</option>
          <option value="academic">Academic Distress / Pressure</option>
          <option value="facilities">Hostel & Living Conditions</option>
          <option value="safety">Campus Safety Hazard</option>
          <option value="other">Other Concern</option>
        </select>
      </div>

      <div className="form-group">
        <label htmlFor="description">Describe your situation or grievance</label>
        <textarea
          id="description"
          rows={5}
          placeholder="Please describe what happened in as much detail as you are comfortable sharing..."
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          required
          minLength={5}
        />
      </div>

      <div className="form-checkboxes">
        <label className="checkbox-label">
          <input 
            type="checkbox" 
            checked={confidentialityRequested}
            onChange={(e) => setConfidentialityRequested(e.target.checked)}
          />
          <span>Request strict confidentiality (Staff will not disclose your identity)</span>
        </label>

        <label className="checkbox-label danger-flag">
          <input 
            type="checkbox" 
            checked={immediateDanger}
            onChange={(e) => setImmediateDanger(e.target.checked)}
          />
          <span>🚨 There is an immediate threat to physical safety or wellbeing</span>
        </label>
      </div>

      {immediateDanger && (
        <div className="danger-warning-box">
          <p>⚠️ If someone is in immediate physical danger right now, please also call <strong>112</strong> or <strong>14416</strong> immediately.</p>
        </div>
      )}

      <button 
        type="submit" 
        className="submit-complaint-btn"
        disabled={isSubmitting || description.trim().length < 5}
      >
        {isSubmitting ? "Submitting Securely..." : "Submit Grievance"}
      </button>
    </form>
  );
}
