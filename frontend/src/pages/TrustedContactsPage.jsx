import React, { useState, useEffect } from 'react';
import ContactConsentSettings from '../components/ContactConsentSettings';
import MessagePreviewConfirmation from '../components/MessagePreviewConfirmation';
import AlertDeliveryStatus from '../components/AlertDeliveryStatus';
import { api, getAuthToken } from '../api/client';

export default function TrustedContactsPage({ onOpenAuth, authToken }) {
  const [contacts, setContacts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notificationStatus, setNotificationStatus] = useState('');
  const [showAddForm, setShowAddForm] = useState(false);

  // Alert preview & dispatch state for manual outreach from this page
  const [previewData, setPreviewData] = useState(null);
  const [dispatchResult, setDispatchResult] = useState(null);
  const [isAlertSubmitting, setIsAlertSubmitting] = useState(false);
  const [alertError, setAlertError] = useState(null);

  const [form, setForm] = useState({
    name: '',
    relationship: 'friend',
    phone: '',
    priority: 1,
    is_primary: false,
  });

  const hasToken = Boolean(getAuthToken() || authToken);

  const loadContacts = async () => {
    if (!getAuthToken()) {
      setLoading(false);
      return;
    }
    try {
      setLoading(true);
      const data = await api.getContacts();
      setContacts(data);
    } catch (err) {
      console.error("[TrustedContacts] Error loading contacts:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (hasToken) {
      loadContacts();
    } else {
      setLoading(false);
    }
  }, [hasToken, authToken]);

  if (!hasToken) {
    return (
      <div className="page-container trusted-contacts-page">
        <div className="page-header">
          <h2>Trusted Support Network</h2>
          <p>Add friends, family, or mentors who can support you when times are difficult.</p>
        </div>
        <div className="auth-required-card">
          <div className="auth-icon">🔒</div>
          <h3>Sign In Required</h3>
          <p>Please log in with your phone number to access and manage your private trusted contacts.</p>
          {onOpenAuth && (
            <button onClick={onOpenAuth} className="sign-in-prompt-btn">
              Sign In with Phone OTP
            </button>
          )}
        </div>
      </div>
    );
  }

  const handleAdd = async (e) => {
    e.preventDefault();
    if (!form.name || !form.phone) return;
    try {
      await api.addContact(form);
      setForm({ name: '', relationship: 'friend', phone: '', priority: 1, is_primary: false });
      setShowAddForm(false);
      setNotificationStatus("✓ Trusted contact added. Note: Alert sharing is OFF by default until you invite them.");
      setTimeout(() => setNotificationStatus(''), 7000);
      await loadContacts();
    } catch (err) {
      alert(err.message || 'Error adding contact');
    }
  };

  const handleUpdate = async (id, updates) => {
    await api.updateContact(id, updates);
    await loadContacts();
  };

  const handleSendInvite = async (id) => {
    const res = await api.sendContactInvitation(id);
    await loadContacts();
    return res;
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Are you sure you want to remove this trusted contact?')) return;
    try {
      await api.deleteContact(id);
      await loadContacts();
    } catch (err) {
      alert(err.message || 'Error deleting contact');
    }
  };

  const handleStartManualCheckIn = async (contact) => {
    if (contact.status !== 'accepted' || !contact.allows_support_alerts || !contact.is_safe || !contact.is_available) {
      alert("This contact cannot receive check-in alerts until they accept your invitation and alerts are enabled.");
      return;
    }

    try {
      setIsAlertSubmitting(true);
      const preview = await api.previewSupportAlert(contact.id);
      setPreviewData(preview);
    } catch (err) {
      alert(err.message || "Failed to initialize check-in preview.");
    } finally {
      setIsAlertSubmitting(false);
    }
  };

  const handleConfirmAlert = async (approvalToken, contactId, exactMessage) => {
    setIsAlertSubmitting(true);
    setAlertError(null);
    const idempotencyKey = `idemp-manual-${Date.now()}-${Math.random().toString(36).substring(2, 8)}`;
    try {
      const dispatch = await api.confirmSupportAlert(approvalToken, contactId, exactMessage, idempotencyKey);
      setDispatchResult(dispatch);
      setPreviewData(null);
    } catch (err) {
      setAlertError(err.message || "Failed to dispatch alert.");
    } finally {
      setIsAlertSubmitting(false);
    }
  };

  return (
    <div className="page-container trusted-contacts-page">
      <div className="page-header flex-header">
        <div>
          <h2>Trusted Support Network</h2>
          <p>Designate trusted friends, family, or mentors who can check in on you when things feel heavy.</p>
        </div>
        <button 
          className="add-contact-btn"
          onClick={() => setShowAddForm(!showAddForm)}
        >
          {showAddForm ? '✕ Close Form' : '+ Add Trusted Contact'}
        </button>
      </div>

      {notificationStatus && (
        <div className="notification-toast">
          {notificationStatus}
        </div>
      )}

      {/* Add Contact Form */}
      {showAddForm && (
        <form className="add-contact-form" onSubmit={handleAdd}>
          <div className="form-header-badge">New Support Contact</div>
          <h3>Add New Trusted Contact</h3>
          <p className="form-disclaimer">
            Alert sharing is off by default. Adding a contact will not notify them until you choose to send an invitation.
          </p>

          <div className="form-row">
            <div className="form-group">
              <label>Full Name</label>
              <input 
                type="text" 
                required 
                placeholder="e.g. Ramesh Kumar"
                value={form.name}
                onChange={(e) => setForm(prev => ({ ...prev, name: e.target.value }))}
              />
            </div>
            <div className="form-group">
              <label>Relationship</label>
              <select 
                value={form.relationship}
                onChange={(e) => setForm(prev => ({ ...prev, relationship: e.target.value }))}
              >
                <option value="friend">Friend / Peer</option>
                <option value="roommate">Roommate</option>
                <option value="sibling">Sibling</option>
                <option value="parent">Parent / Guardian</option>
                <option value="mentor">Mentor / Faculty</option>
                <option value="counselor">Counselor</option>
              </select>
            </div>
            <div className="form-group">
              <label>10-Digit Mobile Number</label>
              <input 
                type="tel" 
                required 
                pattern="[0-9]{10}"
                placeholder="9876543210"
                value={form.phone}
                onChange={(e) => setForm(prev => ({ ...prev, phone: e.target.value }))}
              />
            </div>
          </div>

          <div className="form-checkbox-row">
            <label className="checkbox-label">
              <input 
                type="checkbox"
                checked={form.is_primary}
                onChange={(e) => setForm(prev => ({ ...prev, is_primary: e.target.checked }))}
              />
              <span>Set as my Primary Support Contact (First choice for check-ins)</span>
            </label>
          </div>

          <div className="form-actions-row">
            <button type="button" className="btn-cancel" onClick={() => setShowAddForm(false)}>Cancel</button>
            <button type="submit" className="save-btn">Save Contact</button>
          </div>
        </form>
      )}

      {/* Contacts List & Consent Management */}
      {loading ? (
        <div className="loading-container">
          <span className="dot-pulse"></span>
          <p className="loading-text">Loading your trusted network...</p>
        </div>
      ) : contacts.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">🤝</div>
          <p>No trusted contacts added yet.</p>
          <p className="subtext">
            Having someone you trust in your corner can provide relief when times are stressful.
            Contacts will only be reached when you explicitly approve an alert.
          </p>
          <button 
            type="button" 
            className="sign-in-prompt-btn" 
            onClick={() => setShowAddForm(true)}
          >
            + Add Your First Contact
          </button>
        </div>
      ) : (
        <div className="contacts-management-wrapper">
          <ContactConsentSettings 
            contacts={contacts}
            onUpdateContact={handleUpdate}
            onSendInvitation={handleSendInvite}
            onDeleteContact={handleDelete}
            onTestCheckIn={handleStartManualCheckIn}
          />
        </div>
      )}

      {/* Manual Check-in Preview Modal */}
      {previewData && (
        <MessagePreviewConfirmation 
          previewData={previewData}
          onConfirmAlert={handleConfirmAlert}
          onBack={() => setPreviewData(null)}
          onCancel={() => setPreviewData(null)}
          isSubmitting={isAlertSubmitting}
          errorMessage={alertError}
        />
      )}

      {/* Manual Check-in Delivery Status Modal */}
      {dispatchResult && (
        <AlertDeliveryStatus 
          initialDispatch={dispatchResult}
          onClose={() => setDispatchResult(null)}
        />
      )}
    </div>
  );
}
