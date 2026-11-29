import React, { useState } from 'react';

export default function LandingPage({ onStartChat, onOpenAuth }) {
  const [email, setEmail] = useState('');
  const [name, setName] = useState('');
  const [college, setCollege] = useState('');
  const [isSubmitted, setIsSubmitted] = useState(false);

  const handleEarlyAccessSubmit = (e) => {
    e.preventDefault();
    if (!email.trim()) return;

    // Save locally or in state for MVP early access capture
    const existing = JSON.parse(localStorage.getItem('nanba_early_access') || '[]');
    existing.push({ email, name, college, ts: new Date().toISOString() });
    localStorage.setItem('nanba_early_access', JSON.stringify(existing));

    setIsSubmitted(true);
  };

  return (
    <div style={{ maxWidth: '1000px', margin: '0 auto', padding: '16px' }}>
      {/* Hero Section */}
      <section style={{ textAlign: 'center', padding: '48px 16px 36px', position: 'relative' }}>
        <div
          style={{
            display: 'inline-block',
            padding: '6px 16px',
            borderRadius: '9999px',
            background: 'rgba(99, 102, 241, 0.15)',
            border: '1px solid rgba(99, 102, 241, 0.4)',
            color: '#a5b4fc',
            fontSize: '0.85rem',
            fontWeight: '600',
            marginBottom: '16px',
            letterSpacing: '0.025em',
          }}
        >
          ✨ Student Wellbeing & Safety Companion
        </div>

        <h1
          style={{
            fontSize: 'clamp(2rem, 5vw, 3.25rem)',
            fontWeight: '800',
            lineHeight: 1.2,
            marginBottom: '16px',
            background: 'linear-gradient(135deg, #ffffff 40%, #a5b4fc 100%)',
            WebkitBackgroundClip: 'text',
            WebkitTextFillColor: 'transparent',
          }}
        >
          Your Friend Through Stress, Exams & Campus Life.
        </h1>

        <p
          style={{
            fontSize: 'clamp(1rem, 2vw, 1.2rem)',
            color: '#94a3b8',
            maxWidth: '680px',
            margin: '0 auto 28px',
            lineHeight: 1.6,
          }}
        >
          Nanba is an AI companion built for college students. Get compassionate listening, evidence-based grounding techniques, exam stress guidance, and confidential campus support whenever you need it.
        </p>

        <div style={{ display: 'flex', gap: '14px', justifyContent: 'center', flexWrap: 'wrap' }}>
          <button
            className="btn btn-primary"
            onClick={onStartChat}
            style={{
              padding: '14px 28px',
              fontSize: '1.05rem',
              fontWeight: '700',
              borderRadius: '12px',
              boxShadow: '0 8px 20px -4px rgba(99, 102, 241, 0.5)',
            }}
          >
            Start Free Chat with Nanba →
          </button>
          <a
            href="#early-access"
            className="btn btn-secondary"
            style={{
              padding: '14px 24px',
              fontSize: '1rem',
              fontWeight: '600',
              borderRadius: '12px',
              textDecoration: 'none',
              display: 'inline-flex',
              alignItems: 'center',
            }}
          >
            Join Campus Pilot
          </a>
        </div>
      </section>

      {/* Prominent Safety Disclaimer */}
      <section
        style={{
          margin: '24px 0 40px',
          padding: '20px 24px',
          borderRadius: '16px',
          background: 'rgba(234, 179, 8, 0.08)',
          border: '1px solid rgba(234, 179, 8, 0.3)',
          display: 'flex',
          gap: '16px',
          alignItems: 'flex-start',
        }}
      >
        <span style={{ fontSize: '1.8rem', lineHeight: 1 }}>🛡️</span>
        <div>
          <div style={{ fontSize: '1rem', fontWeight: '700', color: '#facc15', marginBottom: '4px' }}>
            NANBA is your friend, not a therapist.
          </div>
          <p style={{ margin: 0, fontSize: '0.9rem', color: '#cbd5e1', lineHeight: 1.5 }}>
            Nanba AI is designed for active listening, coping skills, and safety routing. It is <strong>not</strong> a licensed doctor, psychiatrist, or emergency dispatch service, and cannot diagnose mental health disorders. If you are in crisis, free national helplines are available 24/7: <strong>Tele-MANAS (14416)</strong> or <strong>Emergency (112)</strong>.
          </p>
        </div>
      </section>

      {/* Features Grid */}
      <section style={{ margin: '40px 0' }}>
        <h2 style={{ textAlign: 'center', fontSize: '1.8rem', fontWeight: '700', marginBottom: '32px' }}>
          Built for Student Safety & Emotional Wellbeing
        </h2>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '20px' }}>
          <div className="card" style={{ padding: '24px', borderRadius: '16px' }}>
            <div style={{ fontSize: '2rem', marginBottom: '12px' }}>⚡</div>
            <h3 style={{ fontSize: '1.2rem', fontWeight: '700', marginBottom: '8px' }}>
              Deterministic Crisis Safety
            </h3>
            <p style={{ color: '#94a3b8', fontSize: '0.92rem', lineHeight: 1.6 }}>
              Pre-LLM safety logic detects acute distress in English, Tamil, and Tanglish. In crisis, normal AI generation is immediately bypassed to surface 24/7 helplines and alert duty counselors.
            </p>
          </div>

          <div className="card" style={{ padding: '24px', borderRadius: '16px' }}>
            <div style={{ fontSize: '2rem', marginBottom: '12px' }}>🤝</div>
            <h3 style={{ fontSize: '1.2rem', fontWeight: '700', marginBottom: '8px' }}>
              Trusted Support Network
            </h3>
            <p style={{ color: '#94a3b8', fontSize: '0.92rem', lineHeight: 1.6 }}>
              Connect with chosen roommates, peers, or family. Messages are only sent with your explicit, one-click preview and consent. No silent background alerts.
            </p>
          </div>

          <div className="card" style={{ padding: '24px', borderRadius: '16px' }}>
            <div style={{ fontSize: '2rem', marginBottom: '12px' }}>📚</div>
            <h3 style={{ fontSize: '1.2rem', fontWeight: '700', marginBottom: '8px' }}>
              15 Verified Coping Guides
            </h3>
            <p style={{ color: '#94a3b8', fontSize: '0.92rem', lineHeight: 1.6 }}>
              From 4-4-4 box breathing to CBT cognitive reframing, sleep hygiene, and exam Pomodoro techniques, Nanba provides actionable wellbeing tools tailored for college pressure.
            </p>
          </div>

          <div className="card" style={{ padding: '24px', borderRadius: '16px' }}>
            <div style={{ fontSize: '2rem', marginBottom: '12px' }}>🔒</div>
            <h3 style={{ fontSize: '1.2rem', fontWeight: '700', marginBottom: '8px' }}>
              Zero Surveillance & 90-Day TTL
            </h3>
            <p style={{ color: '#94a3b8', fontSize: '0.92rem', lineHeight: 1.6 }}>
              No facial cameras, hidden trackers, or permanent risk tags. Conversations automatically expire and purge after 90 days to protect your privacy and campus record.
            </p>
          </div>
        </div>
      </section>

      {/* Early Access Form Section */}
      <section
        id="early-access"
        className="card"
        style={{
          margin: '48px 0 32px',
          padding: '36px 24px',
          borderRadius: '20px',
          textAlign: 'center',
          background: 'linear-gradient(180deg, rgba(30, 41, 59, 0.7) 0%, rgba(15, 23, 42, 0.9) 100%)',
          border: '1px solid rgba(99, 102, 241, 0.3)',
        }}
      >
        <h2 style={{ fontSize: '1.75rem', fontWeight: '700', marginBottom: '10px' }}>
          Bring Nanba AI to Your College Campus
        </h2>
        <p style={{ color: '#94a3b8', maxWidth: '540px', margin: '0 auto 24px', fontSize: '0.95rem' }}>
          Launching December 15, 2026. Join our early access pilot to get priority onboarding for your university hostel, department, or student welfare council.
        </p>

        {isSubmitted ? (
          <div style={{ padding: '20px', background: 'rgba(16, 185, 129, 0.15)', border: '1px solid #10b981', borderRadius: '12px', color: '#6ee7b7', maxWidth: '440px', margin: '0 auto' }}>
            <div style={{ fontSize: '1.5rem', marginBottom: '6px' }}>🎉</div>
            <strong>Thank you for signing up!</strong>
            <p style={{ margin: '4px 0 0', fontSize: '0.85rem' }}>
              We'll notify {email} when campus pilot invitations open.
            </p>
          </div>
        ) : (
          <form
            onSubmit={handleEarlyAccessSubmit}
            style={{ maxWidth: '440px', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '12px' }}
          >
            <input
              type="text"
              placeholder="Your Full Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              style={{
                padding: '12px 16px',
                borderRadius: '10px',
                border: '1px solid rgba(255,255,255,0.15)',
                background: 'rgba(0,0,0,0.25)',
                color: '#fff',
                fontSize: '0.95rem',
              }}
            />
            <input
              type="email"
              placeholder="College / Student Email Address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              style={{
                padding: '12px 16px',
                borderRadius: '10px',
                border: '1px solid rgba(255,255,255,0.15)',
                background: 'rgba(0,0,0,0.25)',
                color: '#fff',
                fontSize: '0.95rem',
              }}
            />
            <input
              type="text"
              placeholder="College / University Name"
              value={college}
              onChange={(e) => setCollege(e.target.value)}
              style={{
                padding: '12px 16px',
                borderRadius: '10px',
                border: '1px solid rgba(255,255,255,0.15)',
                background: 'rgba(0,0,0,0.25)',
                color: '#fff',
                fontSize: '0.95rem',
              }}
            />
            <button
              type="submit"
              className="btn btn-primary"
              style={{ padding: '13px', fontWeight: '700', fontSize: '1rem', borderRadius: '10px' }}
            >
              Request Early Access
            </button>
            <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
              Zero spam. We never share student emails with advertisers.
            </div>
          </form>
        )}
      </section>

      {/* Footer Helplines */}
      <footer style={{ textAlign: 'center', padding: '24px 16px', borderTop: '1px solid rgba(255,255,255,0.1)', color: '#64748b', fontSize: '0.85rem' }}>
        <p style={{ margin: '0 0 6px' }}>
          <strong>Emergency Contacts:</strong> Tele-MANAS: <span style={{ color: '#a5b4fc' }}>14416</span> | National Helpline: <span style={{ color: '#a5b4fc' }}>112</span> | KIRAN: <span style={{ color: '#a5b4fc' }}>1800-599-0019</span>
        </p>
        <p style={{ margin: 0 }}>
          © 2026 Nanba AI — Student Wellbeing & Safety Platform.
        </p>
      </footer>
    </div>
  );
}
