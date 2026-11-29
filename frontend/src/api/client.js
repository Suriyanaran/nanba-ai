/**
 * frontend/src/api/client.js
 * Centralized API client for Nanba AI with token management and offline resilience.
 */

const BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8001';

export const getAuthToken = () => {
  const token = localStorage.getItem('nanba_token');
  if (!token || token === 'undefined' || token === 'null' || token.trim() === '') {
    return null;
  }
  return token;
};
export const setAuthToken = (token) => {
  if (token) {
    localStorage.setItem('nanba_token', token);
  }
};
export const removeAuthToken = () => localStorage.removeItem('nanba_token');

export const getUserRole = () => localStorage.getItem('nanba_role') || 'student';
export const setUserRole = (role) => localStorage.setItem('nanba_role', role);

async function request(endpoint, options = {}) {
  const token = getAuthToken();

  // Safe debug log: verifies token presence without logging sensitive credentials
  if (token) {
    console.debug(`[API Client] Sending request to ${endpoint} with Bearer token (length: ${token.length})`);
  } else {
    console.debug(`[API Client] Sending request to ${endpoint} without token`);
  }

  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  try {
    const res = await fetch(`${BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });

    if (res.status === 401) {
      console.warn(`[API Client] 401 Unauthorized received for ${endpoint}. Clearing expired/invalid token.`);
      removeAuthToken();
      localStorage.removeItem('nanba_role');
      window.dispatchEvent(new CustomEvent('nanba_auth_expired'));
      throw new Error("Your session expired. Please log in again.");
    }

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(errorData.detail || `Request failed with status ${res.status}`);
    }

    return await res.json();
  } catch (err) {
    if (!navigator.onLine) {
      throw new Error("You appear to be offline. Please check your network connection.");
    }
    throw err;
  }
}

export const api = {
  // Auth
  sendOtp: (phone) => request('/auth/otp', { method: 'POST', body: JSON.stringify({ phone }) }),
  verifyOtp: (phone, otp) => request('/auth/verify', { method: 'POST', body: JSON.stringify({ phone, otp }) }),
  getProfile: () => request('/auth/me'),

  // Chat
  sendMessage: (text, session_id = null) => 
    request('/chat', { 
      method: 'POST', 
      body: JSON.stringify({ text, session_id: session_id ? Number(session_id) : null }) 
    }),
  getHistory: (sessionId) => request(`/chat/${sessionId}/history`),

  // Safety & Resources
  getResources: () => request('/safety/resources'),
  getDisclosure: () => request('/safety/disclosure'),
  affirmSafe: (sessionId, answers = {}) => 
    request('/safety/affirm-safe', { 
      method: 'POST', 
      body: JSON.stringify({ session_id: sessionId ? Number(sessionId) : null, answers }) 
    }),

  // Trusted Contacts
  getContacts: () => request('/trusted-contacts'),
  addContact: (contact) => request('/trusted-contacts', { method: 'POST', body: JSON.stringify(contact) }),
  updateContact: (id, updates) => request(`/trusted-contacts/${id}`, { method: 'PATCH', body: JSON.stringify(updates) }),
  deleteContact: (id) => request(`/trusted-contacts/${id}`, { method: 'DELETE' }),
  sendContactInvitation: (id) => request(`/trusted-contacts/${id}/send-invitation`, { method: 'POST' }),
  sendSupportRequest: (contactId, message) => 
    request('/support-requests', { method: 'POST', body: JSON.stringify({ contact_id: contactId, message }) }),

  // Phase 2: Trusted Support Alerts
  previewSupportAlert: (contactId, customMessage = null, sessionId = null) =>
    request('/support-alerts/preview', {
      method: 'POST',
      body: JSON.stringify({
        contact_id: contactId,
        custom_message: customMessage,
        session_id: sessionId ? Number(sessionId) : null,
      }),
    }),
  confirmSupportAlert: (approvalToken, contactId, exactMessage, idempotencyKey = null, sessionId = null) =>
    request('/support-alerts/confirm', {
      method: 'POST',
      body: JSON.stringify({
        approval_token: approvalToken,
        contact_id: contactId,
        exact_message: exactMessage,
        idempotency_key: idempotencyKey,
        session_id: sessionId ? Number(sessionId) : null,
      }),
    }),
  getSupportAlertStatus: (dispatchId) => request(`/support-alerts/${dispatchId}/status`),
  dismissSupportPrompt: (sessionId = null, reason = 'dismissed_by_student') =>
    request('/support-alerts/dismiss-prompt', {
      method: 'POST',
      body: JSON.stringify({
        session_id: sessionId ? Number(sessionId) : null,
        reason,
      }),
    }),

  // Contact Invitation (Public / Neutral)
  getInvitationDetails: (token) => request(`/contacts/invitation/${token}`),
  respondToInvitation: (token, action, optOutReason = null) =>
    request(`/contacts/invitation/${token}/respond`, {
      method: 'POST',
      body: JSON.stringify({ action, opt_out_reason: optOutReason }),
    }),

  // Complaints
  fileComplaint: (complaint) => request('/complaints', { method: 'POST', body: JSON.stringify(complaint) }),
  getMyComplaints: () => request('/complaints/my'),
  getComplaintDetails: (id) => request(`/complaints/${id}`),

  // Mood Check-in & Trends
  submitMood: (moodScore, note = '', stressLevel = 3) =>
    request('/api/mood', {
      method: 'POST',
      body: JSON.stringify({ mood_score: Number(moodScore), note, stress_level: Number(stressLevel) }),
    }),
  getMoodTrends: (userId) => request(`/api/mood/trends/${userId}`),
  getMyMoodLogs: () => request('/api/mood/my'),

  // Staff & Counselor Queue
  getStaffQueue: () => request('/staff/queue'),
  getStaffRiskEvents: (filter = '') => request(`/staff/risk-events${filter ? `?status_filter=${filter}` : ''}`),
  getStaffComplaints: () => request('/staff/complaints'),
  acknowledgeRiskEvent: (id) => request(`/staff/risk-events/${id}/acknowledge`, { method: 'POST' }),
  resolveRiskEvent: (id, outcomeSummary) => 
    request(`/staff/risk-events/${id}/resolve`, { 
      method: 'POST', 
      body: JSON.stringify({ outcome_summary: outcomeSummary }) 
    }),
};
