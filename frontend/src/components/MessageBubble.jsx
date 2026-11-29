import React from 'react';

export default function MessageBubble({ message }) {
  const isUser = message.role === 'user';
  return (
    <div className={`message-wrapper ${isUser ? 'user' : 'ai'}`}>
      <div className={`message ${isUser ? 'user' : 'ai'}`}>
        {!isUser && (
          <div className="ai-badge">
            <span className="dot"></span> Nanba AI Companion
          </div>
        )}
        <div className="message-content">{message.text}</div>
        {message.ts && (
          <div className="message-time">
            {new Date(message.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </div>
        )}
      </div>
    </div>
  );
}
