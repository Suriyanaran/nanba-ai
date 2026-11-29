import React, { useState } from 'react';

/**
 * ContactConsentSettings
 * Manages consent boundaries, invitation dispatch, primary/alternative designations,
 * and safe/unavailable toggles for trusted contacts.
 */
export default function ContactConsentSettings({
  contacts = [],
  onUpdateContact,
  onSendInvitation,
  onDeleteContact,
  onTestCheckIn,
}) {
  const [actionFeedback, setActionFeedback] = useState({});
  const [loadingContactId, setLoadingContactId] = useState(null);

  const handleToggleAlerts = async (contact) => {
    const nextVal = !contact.allows_support_alerts;
    if (nextVal && (contact.status === 'opted_out' || contact.status === 'declined')) {
      alert("This contact has opted out of notifications and cannot be enabled.");
      return;
    }

    setLoadingContactId(contact.id);
    try {
      await onUpdateContact(contact.id, { allows_support_alerts: nextVal });
      setActionFeedback(prev => ({
        ...prev,
        [contact.id]: nextVal ? "Alert sharing enabled." : "Alert sharing disabled."
      }));
      setTimeout(() => setActionFeedback(prev => ({ ...prev, [contact.id]: null })), 4000);
    } catch (err) {
      alert(err.message || "Failed to update alert sharing.");
    } finally {
      setLoadingContactId(null);
    }
  };

  const handleTogglePrimary = async (contact) => {
    if (contact.is_primary) return; // Already primary
    setLoadingContactId(contact.id);
    try {
      await onUpdateContact(contact.id, { is_primary: true });
      setActionFeedback(prev => ({ ...prev, [contact.id]: "Set as primary support contact." }));
      setTimeout(() => setActionFeedback(prev => ({ ...prev, [contact.id]: null })), 4000);
    } catch (err) {
      alert(err.message || "Failed to update primary contact.");
    } finally {
      setLoadingContactId(null);
    }
  };

  const handleToggleSafe = async (contact) => {
    const nextVal = !contact.is_safe;
    setLoadingContactId(contact.id);
    try {
      await onUpdateContact(contact.id, { is_safe: nextVal });
      setActionFeedback(prev => ({
        ...prev,
        [contact.id]: nextVal ? "Marked as safe." : "Marked as unsafe (alerts blocked)."
      }));
      setTimeout(() => setActionFeedback(prev => ({ ...prev, [contact.id]: null })), 4000);
    } catch (err) {
      alert(err.message || "Failed to update safety status.");
    } finally {
      setLoadingContactId(null);
    }
  };

  const handleToggleAvailable = async (contact) => {
    const nextVal = !contact.is_available;
    setLoadingContactId(contact.id);
    try {
      await onUpdateContact(contact.id, { is_available: nextVal });
      setActionFeedback(prev => ({
        ...prev,
        [contact.id]: nextVal ? "Marked as available." : "Marked as unavailable."
      }));
      setTimeout(() => setActionFeedback(prev => ({ ...prev, [contact.id]: null })), 4000);
    } catch (err) {
      alert(err.message || "Failed to update availability.");
    } finally {
      setLoadingContactId(null);
    }
  };

  const handleSendInvite = async (contact) => {
    setLoadingContactId(contact.id);
    try {
      const res = await onSendInvitation(contact.id);
      setActionFeedback(prev => ({
        ...prev,
        [contact.id]: `✓ Invitation sent: ${res.message || 'Invitation SMS sent.'}`
      }));
      setTimeout(() => setActionFeedback(prev => ({ ...prev, [contact.id]: null })), 6000);
    } catch (err) {
      alert(err.message || "Failed to send invitation.");
    } finally {
      setLoadingContactId(null);
    }
  };

  return (
    <div className="contact-consent-settings-container">
      {/* Policy & Privacy Banner */}
      <div className="consent-policy-banner">
        <div className="policy-icon">🛡️</div>
        <div className="policy-text">
          <h4>Consent & Alert Boundaries</h4>
          <p>
            Alert sharing is <strong>off by default</strong>. Adding someone as a trusted contact does 
            <em> not</em> authorize Nanba to message them about your wellbeing.
            Before any support check-in can be sent, you must enable alert sharing and the contact must accept your neutral invitation.
            You can mark contacts as primary, alternative, unavailable, or unsafe at any time.
          </p>
        </div>
      </div>

      <div className="consent-contacts-list">
        {contacts.map(contact => {
          const feedback = actionFeedback[contact.id];
          const isLoading = loadingContactId === contact.id;

          return (
            <div key={contact.id} className={`consent-contact-row-card ${!contact.is_safe ? 'unsafe-flagged' : ''}`}>
              <div className="row-main-info">
                <div className="row-header-line">
                  <div className="avatar-small">
                    {contact.name.charAt(0).toUpperCase()}
                  </div>
                  <div>
                    <h4 className="contact-title">{contact.name}</h4>
                    <span className="relation-tag">{contact.relationship}</span>
                    {contact.is_primary ? (
                      <span className="badge-primary">⭐ Primary</span>
                    ) : (
                      <button 
                        type="button" 
                        className="btn-set-primary"
                        onClick={() => handleTogglePrimary(contact)}
                        disabled={isLoading}
                        title="Set this contact as your first-choice check-in contact"
                      >
                        Make Primary
                      </button>
                    )}
                  </div>
                </div>

                <div className="row-meta-line">
                  <span className="phone-mask">📞 *******{contact.phone.slice(-4)}</span>
                  
                  {/* Status Badges */}
                  {contact.status === 'accepted' && (
                    <span className="badge-status accepted">✓ Invitation Accepted</span>
                  )}
                  {contact.status === 'pending_invitation' && (
                    <span className="badge-status pending">⏳ Invitation Pending</span>
                  )}
                  {contact.status === 'opted_out' && (
                    <span className="badge-status opted-out">🚫 Opted Out</span>
                  )}
                  {contact.status === 'declined' && (
                    <span className="badge-status declined">✕ Invitation Declined</span>
                  )}

                  {!contact.is_safe && (
                    <span className="badge-status unsafe">⚠️ Marked Unsafe</span>
                  )}
                  {!contact.is_available && (
                    <span className="badge-status unavailable">⏸️ Unavailable</span>
                  )}
                </div>

                {feedback && (
                  <div className="row-feedback-toast">
                    {feedback}
                  </div>
                )}
              </div>

              {/* Toggles & Controls */}
              <div className="row-toggles-cluster">
                {/* Alert Sharing Toggle */}
                <div className="toggle-item">
                  <div className="toggle-label-group">
                    <span className="toggle-title">Wellbeing Alert Sharing</span>
                    <span className="toggle-sub">Off by default</span>
                  </div>
                  <label className="switch">
                    <input 
                      type="checkbox" 
                      checked={contact.allows_support_alerts} 
                      onChange={() => handleToggleAlerts(contact)}
                      disabled={isLoading || contact.status === 'opted_out' || contact.status === 'declined'}
                    />
                    <span className="slider round"></span>
                  </label>
                </div>

                {/* Safe Toggle */}
                <div className="toggle-item">
                  <div className="toggle-label-group">
                    <span className="toggle-title">Safe Contact</span>
                    <span className="toggle-sub">Uncheck if contact is unsafe</span>
                  </div>
                  <label className="switch">
                    <input 
                      type="checkbox" 
                      checked={contact.is_safe} 
                      onChange={() => handleToggleSafe(contact)}
                      disabled={isLoading}
                    />
                    <span className="slider round"></span>
                  </label>
                </div>

                {/* Available Toggle */}
                <div className="toggle-item">
                  <div className="toggle-label-group">
                    <span className="toggle-title">Available</span>
                    <span className="toggle-sub">Uncheck if busy or away</span>
                  </div>
                  <label className="switch">
                    <input 
                      type="checkbox" 
                      checked={contact.is_available} 
                      onChange={() => handleToggleAvailable(contact)}
                      disabled={isLoading}
                    />
                    <span className="slider round"></span>
                  </label>
                </div>

                {/* Invitation Action */}
                <div className="row-actions-group">
                  {contact.status === 'accepted' && contact.allows_support_alerts && contact.is_safe && contact.is_available && onTestCheckIn && (
                    <button
                      type="button"
                      className="btn-send-invitation ready-action"
                      onClick={() => onTestCheckIn(contact)}
                      disabled={isLoading}
                      title="Send a check-in request with explicit approval preview"
                    >
                      🤝 Ask for Check-In
                    </button>
                  )}
                  {contact.status !== 'accepted' && contact.status !== 'opted_out' && (
                    <button
                      type="button"
                      className="btn-send-invitation"
                      onClick={() => handleSendInvite(contact)}
                      disabled={isLoading}
                    >
                      {contact.invitation_sent_at ? "Resend Invitation SMS" : "Send Neutral Invitation SMS"}
                    </button>
                  )}
                  {onDeleteContact && (
                    <button
                      type="button"
                      className="btn-delete-contact"
                      onClick={() => onDeleteContact(contact.id)}
                      disabled={isLoading}
                      title="Remove contact from support network"
                    >
                      Remove
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
