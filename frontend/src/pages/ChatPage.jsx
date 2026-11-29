import React from 'react';
import ChatWindow from '../components/ChatWindow';

export default function ChatPage({
  messages,
  input,
  setInput,
  onSend,
  isLoading,
  error,
  riskState,
  onAffirmSafe,
  onOpenResources,
  onOpenContacts,
  onGroundingTip,
  sessionId,
}) {
  return (
    <div className="page-container chat-page">
      <ChatWindow
        messages={messages}
        input={input}
        setInput={setInput}
        onSend={onSend}
        isLoading={isLoading}
        error={error}
        riskState={riskState}
        onAffirmSafe={onAffirmSafe}
        onOpenResources={onOpenResources}
        onOpenContacts={onOpenContacts}
        onGroundingTip={onGroundingTip}
        sessionId={sessionId}
      />
    </div>
  );
}
