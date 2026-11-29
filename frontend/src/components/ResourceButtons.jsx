import React from 'react';

export default function ResourceButtons({ resources = [], onCallContact }) {
  return (
    <div className="resource-buttons-grid">
      <a href="tel:14416" className="resource-btn emergency-tele">
        <div className="btn-icon">📞</div>
        <div className="btn-details">
          <strong>Tele-MANAS</strong>
          <span>14416 (Govt 24/7 Helpline)</span>
        </div>
      </a>

      <a href="tel:112" className="resource-btn emergency-112">
        <div className="btn-icon">🚨</div>
        <div className="btn-details">
          <strong>Emergency Services</strong>
          <span>112 (Immediate Response)</span>
        </div>
      </a>

      {onCallContact && (
        <button type="button" onClick={onCallContact} className="resource-btn trusted-call">
          <div className="btn-icon">🤝</div>
          <div className="btn-details">
            <strong>Trusted Contact</strong>
            <span>Reach someone you know</span>
          </div>
        </button>
      )}

      <a href="tel:18005990019" className="resource-btn campus-care">
        <div className="btn-icon">🏛️</div>
        <div className="btn-details">
          <strong>Kiran Helpline</strong>
          <span>1800-599-0019 (Support)</span>
        </div>
      </a>
    </div>
  );
}
