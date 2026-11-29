import React from 'react';

export default function TrustedContactCard({ contact, onNotify, onDelete, onEdit }) {
  return (
    <div className="contact-card">
      <div className="contact-main">
        <div className="contact-avatar">
          {contact.name.charAt(0).toUpperCase()}
        </div>
        <div className="contact-info">
          <h4>{contact.name}</h4>
          <span className="relationship-tag">{contact.relationship}</span>
          <p className="phone-num">📞 {contact.phone}</p>
        </div>
      </div>

      <div className="contact-actions">
        <button 
          type="button" 
          className="notify-btn"
          onClick={() => onNotify(contact)}
          title="Send check-in request"
        >
          Request Check-In
        </button>
        <a href={`tel:${contact.phone}`} className="call-link-btn">
          Call Now
        </a>
        {onDelete && (
          <button 
            type="button" 
            className="delete-btn"
            onClick={() => onDelete(contact.id)}
            title="Remove contact"
          >
            ✕
          </button>
        )}
      </div>
    </div>
  );
}
