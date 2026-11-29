import React, { useState, useEffect } from 'react';
import ChatPage from './pages/ChatPage';
import SafetyPlanPage from './pages/SafetyPlanPage';
import TrustedContactsPage from './pages/TrustedContactsPage';
import ComplaintPage from './pages/ComplaintPage';
import StaffQueuePage from './pages/StaffQueuePage';
import LandingPage from './pages/LandingPage';
import MoodCheckinPage from './pages/MoodCheckinPage';
import MoodTrendsPage from './pages/MoodTrendsPage';
import CrisisModal from './components/CrisisModal';
import { api, getAuthToken, setAuthToken, removeAuthToken, getUserRole, setUserRole } from './api/client';
import './index.css';

function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: "Hi there. I'm Nanba, your AI wellbeing companion. I'm here to listen respectfully, support you, and help you find safe steps forward. How are you feeling today?",
      ts: new Date().toISOString()
    }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [riskState, setRiskState] = useState({
    risk_level: 'normal',
    mode: 'chat',
    resources: [],
    risk_event_id: null,
  });
  const [showCrisisModal, setShowCrisisModal] = useState(false);

  // Auth state
  const [authToken, setToken] = useState(getAuthToken());
  const [userRole, setRole] = useState(getUserRole());
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [authPhone, setAuthPhone] = useState('');
  const [authOtp, setAuthOtp] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [authMsg, setAuthMsg] = useState('');

  // Auto-load resources & listen for session expiration
  useEffect(() => {
    api.getResources()
      .then(res => setRiskState(prev => ({ ...prev, resources: res })))
      .catch(() => {});

    const handleExpired = () => {
      setToken(null);
      setRole('student');
      setShowAuthModal(true);
      setAuthMsg('Your session expired. Please sign in again.');
    };

    window.addEventListener('nanba_auth_expired', handleExpired);
    return () => window.removeEventListener('nanba_auth_expired', handleExpired);
  }, []);


  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userText = input.trim();
    setInput('');
    setError(null);

    // Optimistically append user message
    setMessages(prev => [...prev, {
      role: 'user',
      text: userText,
      ts: new Date().toISOString()
    }]);
    setIsLoading(true);

    try {
      const data = await api.sendMessage(userText, sessionId);
      setSessionId(data.session_id);

      const newRiskState = {
        risk_level: data.risk_level || 'normal',
        mode: data.mode || 'chat',
        resources: data.resources || [],
        risk_event_id: data.risk_event_id,
        safety_check_questions: data.safety_check_questions,
      };
      setRiskState(newRiskState);

      // Append assistant reply
      const replyContent = data.message || data.reply || "I'm here with you.";
      setMessages(prev => [...prev, {
        role: 'assistant',
        text: replyContent,
        ts: new Date().toISOString()
      }]);

      // If critical level, enter full-screen crisis modal
      if (data.risk_level === 'critical' || data.mode === 'crisis') {
        setShowCrisisModal(true);
      }
    } catch (err) {
      console.error(err);
      setError(err.message || "Trouble connecting to Nanba AI service.");
      setMessages(prev => [...prev, {
        role: 'assistant',
        text: "I'm having a brief connection issue. If this is an emergency, please dial 14416 or 112 immediately.",
        ts: new Date().toISOString()
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleAffirmSafe = async (answers = {}) => {
    try {
      await api.affirmSafe(sessionId, answers);
      setShowCrisisModal(false);
      setRiskState(prev => ({ ...prev, risk_level: 'normal', mode: 'chat' }));
      setMessages(prev => [...prev, {
        role: 'assistant',
        text: "Thank you for confirming your safety. Take things gently right now. Remember that reaching out to trusted people or your counselor is always a positive step.",
        ts: new Date().toISOString()
      }]);
    } catch (err) {
      setShowCrisisModal(false);
    }
  };

  const handleRequestOtp = async (e) => {
    e.preventDefault();
    const cleanPhone = authPhone.replace(/\D/g, '');
    if (!cleanPhone || cleanPhone.length !== 10) {
      setAuthMsg('Please enter a valid 10-digit phone number');
      return;
    }
    try {
      setAuthMsg('Sending OTP...');
      const res = await api.sendOtp(cleanPhone);
      setOtpSent(true);
      if (res.otp) {
        setAuthOtp(res.otp);
        setAuthMsg(`OTP Code: ${res.otp} (Auto-filled below)`);
      } else {
        setAuthMsg('OTP sent! Check your server console for the 6-digit code.');
      }
    } catch (err) {
      setAuthMsg(`Error: ${err.message}`);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    const cleanPhone = authPhone.replace(/\D/g, '');
    const cleanOtp = authOtp.trim();
    if (!cleanOtp || cleanOtp.length < 4) {
      setAuthMsg('Please enter the 6-digit OTP code');
      return;
    }
    try {
      setAuthMsg('Verifying code...');
      const res = await api.verifyOtp(cleanPhone, cleanOtp);
      setAuthToken(res.access_token);
      setUserRole(res.role || 'student');
      setToken(res.access_token);
      setRole(res.role || 'student');
      setShowAuthModal(false);
      setAuthMsg('');
      setOtpSent(false);
      setAuthPhone('');
      setAuthOtp('');
    } catch (err) {
      setAuthMsg(`Verification failed: ${err.message}`);
    }
  };

  const handleLogout = () => {
    removeAuthToken();
    setToken(null);
    setRole('student');
  };

  return (
    <div className="nanba-app">
      {/* Critical Level 3 Fullscreen Crisis Modal */}
      {showCrisisModal && (
        <CrisisModal 
          onAffirmSafe={handleAffirmSafe}
          onContactSupport={() => setActiveTab('contacts')}
          resources={riskState.resources}
        />
      )}

      {/* Main Glass Container */}
      <div className="chat-container">
        {/* Header with Navigation and Role Badges */}
        <header className="chat-header">
          <div className="header-brand">
            <div className="avatar">N</div>
            <div className="header-info">
              <div className="brand-title-row">
                <h1>Nanba AI</h1>
                <span className="companion-badge">Wellbeing Companion</span>
              </div>
              <p>Non-medical supportive space for student wellness</p>
            </div>
          </div>

          <nav className="header-nav">
            <button 
              className={`nav-tab ${activeTab === 'landing' ? 'active' : ''}`}
              onClick={() => setActiveTab('landing')}
            >
              🏠 Home
            </button>
            <button 
              className={`nav-tab ${activeTab === 'chat' ? 'active' : ''}`}
              onClick={() => setActiveTab('chat')}
            >
              💬 Chat
            </button>
            <button 
              className={`nav-tab ${activeTab === 'mood' ? 'active' : ''}`}
              onClick={() => setActiveTab('mood')}
            >
              ✨ Mood Check-in
            </button>
            <button 
              className={`nav-tab ${activeTab === 'trends' ? 'active' : ''}`}
              onClick={() => setActiveTab('trends')}
            >
              📊 Trends
            </button>
            <button 
              className={`nav-tab ${activeTab === 'contacts' ? 'active' : ''}`}
              onClick={() => setActiveTab('contacts')}
            >
              🤝 Trusted Network
            </button>
            <button 
              className={`nav-tab ${activeTab === 'safety' ? 'active' : ''}`}
              onClick={() => setActiveTab('safety')}
            >
              🛡️ Helplines
            </button>
            <button 
              className={`nav-tab ${activeTab === 'complaints' ? 'active' : ''}`}
              onClick={() => setActiveTab('complaints')}
            >
              📝 Grievances
            </button>
            <button 
              className={`nav-tab ${activeTab === 'staff' ? 'active' : ''}`}
              onClick={() => setActiveTab('staff')}
            >
              🩺 Counselor
            </button>
          </nav>

          <div className="header-auth-controls">
            {authToken ? (
              <div className="user-pill">
                <span className="role-tag">{userRole}</span>
                <button onClick={handleLogout} className="logout-btn">Sign Out</button>
              </div>
            ) : (
              <button onClick={() => setShowAuthModal(true)} className="login-trigger-btn">
                Sign In (OTP)
              </button>
            )}
            <button 
              className="emergency-panic-btn"
              onClick={() => setShowCrisisModal(true)}
              title="Immediate Crisis Helplines"
            >
              🚨 Crisis Help
            </button>
          </div>
        </header>

        {/* Dynamic Body Content */}
        <main className="app-main-content">
          {activeTab === 'landing' && (
            <LandingPage 
              onStartChat={() => setActiveTab('chat')} 
              onOpenAuth={() => setShowAuthModal(true)} 
            />
          )}

          {activeTab === 'chat' && (
            <ChatPage 
              messages={messages}
              input={input}
              setInput={setInput}
              onSend={handleSend}
              isLoading={isLoading}
              error={error}
              riskState={riskState}
              onAffirmSafe={handleAffirmSafe}
              onOpenResources={() => setActiveTab('safety')}
              onOpenContacts={() => setActiveTab('contacts')}
              onGroundingTip={() => setInput("Can you guide me through a calming breathing exercise?")}
              sessionId={sessionId}
            />
          )}

          {activeTab === 'mood' && (
            <MoodCheckinPage 
              onNavigateToTrends={() => setActiveTab('trends')}
              onNavigateToChat={() => setActiveTab('chat')}
            />
          )}

          {activeTab === 'trends' && (
            <MoodTrendsPage 
              onNavigateToCheckin={() => setActiveTab('mood')}
            />
          )}

          {activeTab === 'safety' && (
            <SafetyPlanPage onContactSupport={() => setActiveTab('contacts')} />
          )}

          {activeTab === 'contacts' && (
            <TrustedContactsPage 
              onOpenAuth={() => setShowAuthModal(true)} 
              authToken={authToken} 
            />
          )}

          {activeTab === 'complaints' && (
            <ComplaintPage />
          )}

          {activeTab === 'staff' && (
            <StaffQueuePage />
          )}
        </main>
      </div>

      {/* Auth Modal */}
      {showAuthModal && (
        <div className="auth-modal-overlay">
          <div className="auth-modal-card">
            <div className="auth-modal-header">
              <h3>Student & Staff Login</h3>
              <button onClick={() => setShowAuthModal(false)} className="close-btn">✕</button>
            </div>
            <p className="auth-subtext">Sign in via phone OTP verification</p>

            {authMsg && <div className="auth-msg-banner">{authMsg}</div>}

            {!otpSent ? (
              <form onSubmit={handleRequestOtp} className="auth-form">
                <label>10-Digit Mobile Number</label>
                <input 
                  type="tel"
                  required
                  placeholder="9876543210"
                  pattern="[0-9]{10}"
                  value={authPhone}
                  onChange={(e) => setAuthPhone(e.target.value)}
                />
                <button type="submit" className="auth-submit-btn">Send OTP Code</button>
              </form>
            ) : (
              <form onSubmit={handleVerifyOtp} className="auth-form">
                <label>Enter 6-Digit OTP</label>
                <input 
                  type="text"
                  required
                  placeholder="123456"
                  maxLength={6}
                  value={authOtp}
                  onChange={(e) => setAuthOtp(e.target.value)}
                />
                <button type="submit" className="auth-submit-btn">Verify & Sign In</button>
                <button 
                  type="button" 
                  className="resend-link"
                  onClick={() => setOtpSent(false)}
                >
                  Change phone number
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
