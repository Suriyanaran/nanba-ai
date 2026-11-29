import React, { useState } from 'react';
import { api } from '../api/client';

const MOOD_OPTIONS = [
  { score: 1, emoji: '😢', label: 'Very Low', desc: 'Overwhelmed or struggling' },
  { score: 2, emoji: '😔', label: 'Down', desc: 'Low energy, feeling anxious' },
  { score: 3, emoji: '😐', label: 'Okay', desc: 'Managing, day is neutral' },
  { score: 4, emoji: '🙂', label: 'Good', desc: 'Calm, productive, steady' },
  { score: 5, emoji: '😊', label: 'Great', desc: 'Energized and positive' },
];

export default function MoodCheckinPage({ onNavigateToTrends, onNavigateToChat }) {
  const [selectedScore, setSelectedScore] = useState(3);
  const [stressLevel, setStressLevel] = useState(3);
  const [note, setNote] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successData, setSuccessData] = useState(null);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSubmitting(true);
    setError(null);

    try {
      const res = await api.submitMood(selectedScore, note, stressLevel);
      setSuccessData(res);
      setNote('');
    } catch (err) {
      setError(err.message || 'Failed to record mood check-in. Please try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="tab-pane active" style={{ maxWidth: '640px', margin: '0 auto', padding: '16px' }}>
      <div className="card" style={{ padding: '24px', borderRadius: '16px' }}>
        <div style={{ textAlign: 'center', marginBottom: '20px' }}>
          <h2 style={{ fontSize: '1.5rem', fontWeight: '700', marginBottom: '8px' }}>
            Daily Mood Check-in
          </h2>
          <p style={{ color: 'var(--text-muted, #94a3b8)', fontSize: '0.95rem' }}>
            Take 30 seconds to pause and tune into how you are feeling right now.
          </p>
        </div>

        {error && (
          <div style={{ padding: '12px 16px', background: 'rgba(239, 68, 68, 0.15)', border: '1px solid #ef4444', borderRadius: '8px', color: '#fca5a5', marginBottom: '16px' }}>
            {error}
          </div>
        )}

        {successData ? (
          <div style={{ textAlign: 'center', padding: '24px 16px' }}>
            <div style={{ fontSize: '3rem', marginBottom: '12px' }}>
              {MOOD_OPTIONS.find(m => m.score === successData.mood_score)?.emoji || '✨'}
            </div>
            <h3 style={{ fontSize: '1.25rem', fontWeight: '600', marginBottom: '8px', color: '#10b981' }}>
              Check-in Logged Successfully!
            </h3>
            <p style={{ color: 'var(--text-muted, #94a3b8)', marginBottom: '20px', fontSize: '0.95rem' }}>
              {successData.mood_score <= 2
                ? "We hear you. Remember to be gentle with yourself today. Try a short breathing exercise or chat with Nanba if you'd like a supportive ear."
                : "Glad you're holding steady or feeling good! Reflecting on what brought peace today helps reinforce positive momentum."}
            </p>
            <div style={{ display: 'flex', gap: '12px', justifyContent: 'center', flexWrap: 'wrap' }}>
              <button
                className="btn btn-secondary"
                onClick={() => setSuccessData(null)}
                style={{ padding: '8px 18px' }}
              >
                Log Another Entry
              </button>
              {onNavigateToTrends && (
                <button
                  className="btn btn-primary"
                  onClick={onNavigateToTrends}
                  style={{ padding: '8px 18px' }}
                >
                  View 30-Day Trends
                </button>
              )}
              {successData.mood_score <= 2 && onNavigateToChat && (
                <button
                  className="btn btn-primary"
                  onClick={onNavigateToChat}
                  style={{ padding: '8px 18px', background: '#6366f1' }}
                >
                  Talk with Nanba
                </button>
              )}
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            {/* Emoji Selector */}
            <div style={{ marginBottom: '24px' }}>
              <label style={{ display: 'block', fontWeight: '600', marginBottom: '12px', textAlign: 'center' }}>
                How is your emotional climate today?
              </label>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '8px' }}>
                {MOOD_OPTIONS.map((opt) => {
                  const isSelected = selectedScore === opt.score;
                  return (
                    <button
                      key={opt.score}
                      type="button"
                      onClick={() => setSelectedScore(opt.score)}
                      style={{
                        padding: '12px 6px',
                        borderRadius: '12px',
                        border: isSelected ? '2px solid #6366f1' : '1px solid rgba(255,255,255,0.1)',
                        background: isSelected ? 'rgba(99, 102, 241, 0.2)' : 'rgba(255,255,255,0.03)',
                        cursor: 'pointer',
                        textAlign: 'center',
                        transition: 'all 0.2s ease',
                      }}
                    >
                      <div style={{ fontSize: '2rem', marginBottom: '4px' }}>{opt.emoji}</div>
                      <div style={{ fontSize: '0.8rem', fontWeight: isSelected ? '700' : '400', color: isSelected ? '#a5b4fc' : '#cbd5e1' }}>
                        {opt.label}
                      </div>
                    </button>
                  );
                })}
              </div>
              <p style={{ textAlign: 'center', marginTop: '8px', fontSize: '0.85rem', color: '#94a3b8' }}>
                {MOOD_OPTIONS.find(m => m.score === selectedScore)?.desc}
              </p>
            </div>

            {/* Stress Level */}
            <div style={{ marginBottom: '20px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}>
                <label style={{ fontWeight: '600', fontSize: '0.9rem' }}>Stress Level (1 = Relaxed, 5 = High Stress):</label>
                <span style={{ fontWeight: '700', color: '#6366f1' }}>{stressLevel} / 5</span>
              </div>
              <input
                type="range"
                min="1"
                max="5"
                value={stressLevel}
                onChange={(e) => setStressLevel(Number(e.target.value))}
                style={{ width: '100%', cursor: 'pointer' }}
              />
            </div>

            {/* Optional Reflection Note */}
            <div style={{ marginBottom: '24px' }}>
              <label style={{ display: 'block', fontWeight: '600', fontSize: '0.9rem', marginBottom: '6px' }}>
                What influenced your mood today? (Optional)
              </label>
              <textarea
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="e.g. Finished my math assignment, slept only 5 hours, feeling a bit homesick..."
                rows={3}
                style={{
                  width: '100%',
                  padding: '10px 14px',
                  borderRadius: '10px',
                  border: '1px solid rgba(255,255,255,0.15)',
                  background: 'rgba(0,0,0,0.2)',
                  color: '#fff',
                  resize: 'vertical',
                }}
              />
            </div>

            {/* Submit */}
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isSubmitting}
              style={{ width: '100%', padding: '12px', fontSize: '1rem', fontWeight: '600' }}
            >
              {isSubmitting ? 'Saving Check-in...' : 'Save Today\'s Check-in'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
