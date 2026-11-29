import React, { useState, useEffect } from 'react';
import ComplaintForm from '../components/ComplaintForm';
import { api } from '../api/client';

export default function ComplaintPage() {
  const [activeTab, setActiveTab] = useState('new');
  const [myComplaints, setMyComplaints] = useState([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [loading, setLoading] = useState(false);

  const loadComplaints = async () => {
    try {
      setLoading(true);
      const data = await api.getMyComplaints();
      setMyComplaints(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'history') {
      loadComplaints();
    }
  }, [activeTab]);

  const handleSubmit = async (complaintData) => {
    setIsSubmitting(true);
    try {
      const res = await api.fileComplaint(complaintData);
      return res;
    } catch (err) {
      alert(err.message || 'Error filing grievance');
      return null;
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="page-container complaint-page">
      <div className="page-header">
        <h2>Student Grievance & Complaint Desk</h2>
        <p>File confidential issues regarding harassment, safety, mental health, or academic distress.</p>
      </div>

      <div className="tab-switcher">
        <button 
          className={`tab-btn ${activeTab === 'new' ? 'active' : ''}`}
          onClick={() => setActiveTab('new')}
        >
          Submit New Grievance
        </button>
        <button 
          className={`tab-btn ${activeTab === 'history' ? 'active' : ''}`}
          onClick={() => setActiveTab('history')}
        >
          My Submissions ({myComplaints.length})
        </button>
      </div>

      {activeTab === 'new' ? (
        <ComplaintForm onSubmit={handleSubmit} isSubmitting={isSubmitting} />
      ) : (
        <div className="complaints-history-list">
          {loading ? (
            <p className="loading-text">Loading submissions...</p>
          ) : myComplaints.length === 0 ? (
            <div className="empty-state">
              <p>You have not filed any grievances yet.</p>
            </div>
          ) : (
            myComplaints.map(item => (
              <div key={item.id} className="complaint-card">
                <div className="complaint-card-header">
                  <span className="case-id">Ticket #{item.id}</span>
                  <span className={`status-badge status-${item.status}`}>
                    {item.status.toUpperCase()}
                  </span>
                </div>
                <div className="complaint-meta">
                  <span className="category-pill">{item.category}</span>
                  {item.immediate_danger && (
                    <span className="danger-pill">🚨 Immediate Danger Flag</span>
                  )}
                  <span className="date-pill">
                    {new Date(item.created_at).toLocaleDateString()}
                  </span>
                </div>
                <p className="complaint-desc">{item.description}</p>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
