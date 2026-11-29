import React, { useRef, useEffect, useState } from 'react';
import MessageBubble from './MessageBubble';
import CrisisBanner from './CrisisBanner';
import SafetyCheckIn from './SafetyCheckIn';
import SupportContactPrompt from './SupportContactPrompt';
import ContactSelector from './ContactSelector';
import MessagePreviewConfirmation from './MessagePreviewConfirmation';
import AlertDeliveryStatus from './AlertDeliveryStatus';
import { api, getAuthToken } from '../api/client';

export default function ChatWindow({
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
  const messagesEndRef = useRef(null);

  // Phase 2: Trusted Support Alert State
  const [promptDismissed, setPromptDismissed] = useState(false);
  const [showContactSelector, setShowContactSelector] = useState(false);
  const [showPreviewModal, setShowPreviewModal] = useState(false);
  const [showDeliveryStatus, setShowDeliveryStatus] = useState(false);
  const [contactsList, setContactsList] = useState([]);
  const [previewData, setPreviewData] = useState(null);
  const [dispatchResult, setDispatchResult] = useState(null);
  const [isAlertSubmitting, setIsAlertSubmitting] = useState(false);
  const [alertError, setAlertError] = useState(null);

  // Reset prompt dismissal when risk level changes
  useEffect(() => {
    if (riskState?.suggest_trusted_contact_alert) {
      setPromptDismissed(false);
    }
  }, [riskState?.suggest_trusted_contact_alert]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading, riskState, promptDismissed]);

  const loadContacts = async () => {
    try {
      const data = await api.getContacts();
      setContactsList(data);
      return data;
    } catch (err) {
      console.warn("Could not load contacts:", err);
      return [];
    }
  };

  const handleOpenSupportOutreach = async () => {
    if (!getAuthToken()) {
      alert("Please sign in with your phone number to access your trusted support network.");
      return;
    }
    setAlertError(null);
    await loadContacts();
    setShowContactSelector(true);
  };

  const handleDismissPrompt = async () => {
    setPromptDismissed(true);
    try {
      await api.dismissSupportPrompt(sessionId, "dismissed_by_student");
    } catch (err) {
      console.warn("Dismiss tracking note:", err);
    }
  };

  const handleSelectContactForAlert = async (contact) => {
    setIsAlertSubmitting(true);
    setAlertError(null);
    try {
      const preview = await api.previewSupportAlert(contact.id, null, sessionId);
      setPreviewData(preview);
      setShowContactSelector(false);
      setShowPreviewModal(true);
    } catch (err) {
      setAlertError(err.message || "Failed to prepare alert preview.");
    } finally {
      setIsAlertSubmitting(false);
    }
  };

  const handleUpdatePreviewText = async (customText) => {
    if (!previewData?.contact_id) return;
    setIsAlertSubmitting(true);
    setAlertError(null);
    try {
      const updatedPreview = await api.previewSupportAlert(previewData.contact_id, customText, sessionId);
      setPreviewData(updatedPreview);
      // Immediately proceed to confirm with newly bound approval token
      await handleConfirmAlert(updatedPreview.approval_token, updatedPreview.contact_id, updatedPreview.exact_message);
    } catch (err) {
      setAlertError(err.message || "Failed to update alert message preview.");
      setIsAlertSubmitting(false);
    }
  };

  const handleConfirmAlert = async (approvalToken, contactId, exactMessage) => {
    setIsAlertSubmitting(true);
    setAlertError(null);
    const idempotencyKey = `idemp-${Date.now()}-${Math.random().toString(36).substring(2, 9)}`;

    try {
      const dispatch = await api.confirmSupportAlert(
        approvalToken,
        contactId,
        exactMessage,
        idempotencyKey,
        sessionId
      );
      setDispatchResult(dispatch);
      setShowPreviewModal(false);
      setShowDeliveryStatus(true);
      setPromptDismissed(true); // Don't badger after successful alert send
    } catch (err) {
      setAlertError(err.message || "Failed to confirm and dispatch alert.");
    } finally {
      setIsAlertSubmitting(false);
    }
  };

  const shouldShowPrompt = 
    riskState?.suggest_trusted_contact_alert && 
    !promptDismissed && 
    !showContactSelector && 
    !showPreviewModal && 
    !showDeliveryStatus;

  return (
    <div className="chat-window-wrapper">
      {/* Level 1 Distressed Banner */}
      {riskState?.risk_level === 'distressed' && (
        <CrisisBanner 
          onOpenResources={onOpenResources}
          onGroundingTip={onGroundingTip}
        />
      )}

      {/* Manual On-Demand Check-In Outreach Trigger Bar */}
      <div className="chat-support-utility-bar">
        <span className="utility-badge">Safe Support</span>
        <button
          type="button"
          className="utility-btn-ask-contact"
          onClick={handleOpenSupportOutreach}
          title="Reach out to a trusted contact for a gentle check-in"
        >
          🤝 Ask Trusted Contact to Check In
        </button>
      </div>

      {/* Messages Scroll Area */}
      <div className="chat-messages" role="log" aria-live="polite">
        {messages.map((msg, idx) => (
          <MessageBubble key={idx} message={msg} />
        ))}

        {isLoading && (
          <div className="message-wrapper ai">
            <div className="message ai typing-bubble">
              <span className="dot-pulse"></span>
              <span className="dot-pulse"></span>
              <span className="dot-pulse"></span>
              <span className="typing-text">Nanba is listening...</span>
            </div>
          </div>
        )}

        {/* Level 1/2 Suggested Trusted Contact Prompt */}
        {shouldShowPrompt && (
          <SupportContactPrompt 
            promptText={riskState?.trusted_contact_alert_prompt}
            onChooseContact={handleOpenSupportOutreach}
            onDismiss={handleDismissPrompt}
          />
        )}

        {/* Level 2 High Concern Interactive Check-In */}
        {riskState?.risk_level === 'high' && (
          <SafetyCheckIn 
            onAffirmSafe={onAffirmSafe}
            onContactSupport={handleOpenSupportOutreach}
            resources={riskState?.resources || []}
          />
        )}

        {error && (
          <div className="error-banner">
            <span>⚠️ {error}</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Chat Input Container */}
      <form className="chat-input-container" onSubmit={onSend}>
        <input
          type="text"
          className="chat-input"
          placeholder="Type how you are feeling... (English, Tanglish, or Tamil)"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={isLoading || riskState?.mode === 'crisis'}
        />
        <button
          type="submit"
          className="send-button"
          disabled={isLoading || !input.trim() || riskState?.mode === 'crisis'}
        >
          Send
        </button>
      </form>

      {/* Step 1: Contact Selector Modal */}
      {showContactSelector && (
        <ContactSelector 
          contacts={contactsList}
          onSelectContact={handleSelectContactForAlert}
          onClose={() => setShowContactSelector(false)}
          onManageContacts={() => {
            setShowContactSelector(false);
            if (onOpenContacts) onOpenContacts();
          }}
        />
      )}

      {/* Step 2: Message Preview & Explicit Confirmation Modal */}
      {showPreviewModal && previewData && (
        <MessagePreviewConfirmation 
          previewData={previewData}
          onConfirmAlert={handleConfirmAlert}
          onUpdatePreviewText={handleUpdatePreviewText}
          onBack={() => {
            setShowPreviewModal(false);
            setShowContactSelector(true);
          }}
          onCancel={() => {
            setShowPreviewModal(false);
            setPreviewData(null);
          }}
          isSubmitting={isAlertSubmitting}
          errorMessage={alertError}
        />
      )}

      {/* Step 3: Granular Delivery Status Modal */}
      {showDeliveryStatus && dispatchResult && (
        <AlertDeliveryStatus 
          initialDispatch={dispatchResult}
          onClose={() => {
            setShowDeliveryStatus(false);
            setDispatchResult(null);
          }}
        />
      )}
    </div>
  );
}
