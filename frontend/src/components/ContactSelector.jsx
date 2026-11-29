import React, { useState } from 'react';

/**
 * ContactSelector
 * Lets student select an eligible trusted contact to receive a support alert.
 * Highlights primary contact and clearly explains eligibility / opt-out states.
 */
export default function ContactSelector({ contacts = [], onSelectContact, onClose, onManageContacts }) {
  const [selectedId, setSelectedId] = useState(null);

  // Categorize contacts
  const primaryContacts = contacts.filter(c => c.is_primary);
  const alternativeContacts = contacts.filter(c => !c.is_primary);

  const isEligible = (c) => {
    return (
      c.status === 'accepted' &&
      c.allows_support_alerts &&
      c.is_safe &&
      c.is_available
    );
  };

  const getIneligibilityReason = (c) => {
    if (!c.is_safe) return "Marked unsafe by you";
    if (!c.is_available) return "Marked temporarily unavailable";
    if (c.status === 'opted_out') return `Opted out (${c.opt_out_reason || 'requested'})`;
    if (c.status === 'declined') return "Contact declined invitation";
    if (c.status === 'pending_invitation') return "Invitation pending acceptance";
    if (!c.allows_support_alerts) return "Wellbeing alert sharing is turned off";
    return null;
  };

  const selectedContact = contacts.find(c => c.id === selectedId);

  return (
    <div className="contact-selector-modal" role="dialog" aria-labelledby="selector-title" aria-modal="true">
      <div className="contact-selector-card">
        <div className="selector-header">
          <div>
            <h3 id="selector-title">Select a Trusted Contact</h3>
            <p className="selector-subtext">Choose who you would like Nanba to contact for a gentle check-in.</p>
          </div>
          <button 
            type="button" 
            className="selector-close-btn"
            onClick={onClose}
            aria-label="Close contact selector"
          >
            ✕
          </button>
        </div>

        {contacts.length === 0 ? (
          <div className="empty-contacts-state">
            <div className="empty-icon">🤝</div>
            <h4>No trusted contacts added yet</h4>
            <p>You haven't added any trusted friends or mentors to your support network.</p>
            {onManageContacts && (
              <button 
                type="button" 
                className="btn-link-action"
                onClick={onManageContacts}
              >
                + Add Trusted Contacts Now
              </button>
            )}
          </div>
        ) : (
          <div className="contact-cards-scroll">
            {/* Primary Contacts */}
            {primaryContacts.length > 0 && (
              <div className="contacts-group">
                <span className="group-label">⭐ Primary Support Contact</span>
                {primaryContacts.map(contact => {
                  const eligible = isEligible(contact);
                  const reason = getIneligibilityReason(contact);
                  const isChecked = selectedId === contact.id;

                  return (
                    <div 
                      key={contact.id}
                      className={`contact-select-item ${isChecked ? 'selected' : ''} ${!eligible ? 'disabled' : ''}`}
                      onClick={() => eligible && setSelectedId(contact.id)}
                      role="button"
                      tabIndex={eligible ? 0 : -1}
                      onKeyDown={(e) => {
                        if (eligible && (e.key === 'Enter' || e.key === ' ')) {
                          e.preventDefault();
                          setSelectedId(contact.id);
                        }
                      }}
                      aria-disabled={!eligible}
                    >
                      <div className="item-radio">
                        <input
                          type="radio"
                          name="support_contact"
                          checked={isChecked}
                          onChange={() => eligible && setSelectedId(contact.id)}
                          disabled={!eligible}
                        />
                      </div>
                      <div className="item-details">
                        <div className="item-name-row">
                          <span className="contact-name">{contact.name}</span>
                          <span className="relation-pill">{contact.relationship}</span>
                          <span className="primary-pill">Primary</span>
                        </div>
                        <div className="item-status-row">
                          <span className="contact-masked-phone">📞 *******{contact.phone.slice(-4)}</span>
                          {eligible ? (
                            <span className="status-badge ready">✓ Ready to Alert</span>
                          ) : (
                            <span className="status-badge ineligible">⚠️ {reason}</span>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Alternative Contacts */}
            {alternativeContacts.length > 0 && (
              <div className="contacts-group">
                <span className="group-label">Alternative Contacts</span>
                {alternativeContacts.map(contact => {
                  const eligible = isEligible(contact);
                  const reason = getIneligibilityReason(contact);
                  const isChecked = selectedId === contact.id;

                  return (
                    <div 
                      key={contact.id}
                      className={`contact-select-item ${isChecked ? 'selected' : ''} ${!eligible ? 'disabled' : ''}`}
                      onClick={() => eligible && setSelectedId(contact.id)}
                      role="button"
                      tabIndex={eligible ? 0 : -1}
                      onKeyDown={(e) => {
                        if (eligible && (e.key === 'Enter' || e.key === ' ')) {
                          e.preventDefault();
                          setSelectedId(contact.id);
                        }
                      }}
                      aria-disabled={!eligible}
                    >
                      <div className="item-radio">
                        <input
                          type="radio"
                          name="support_contact"
                          checked={isChecked}
                          onChange={() => eligible && setSelectedId(contact.id)}
                          disabled={!eligible}
                        />
                      </div>
                      <div className="item-details">
                        <div className="item-name-row">
                          <span className="contact-name">{contact.name}</span>
                          <span className="relation-pill">{contact.relationship}</span>
                        </div>
                        <div className="item-status-row">
                          <span className="contact-masked-phone">📞 *******{contact.phone.slice(-4)}</span>
                          {eligible ? (
                            <span className="status-badge ready">✓ Ready to Alert</span>
                          ) : (
                            <span className="status-badge ineligible">⚠️ {reason}</span>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        <div className="selector-footer">
          {onManageContacts && (
            <button 
              type="button" 
              className="manage-network-link"
              onClick={onManageContacts}
            >
              Manage Contacts & Invitations ⚙️
            </button>
          )}

          <div className="footer-actions">
            <button 
              type="button" 
              className="btn-cancel"
              onClick={onClose}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn-confirm-select"
              disabled={!selectedContact}
              onClick={() => selectedContact && onSelectContact(selectedContact)}
              id="btn-proceed-preview"
            >
              Preview Message →
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
