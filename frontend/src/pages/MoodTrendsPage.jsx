import React, { useState, useEffect } from 'react';
import { ResponsiveContainer, LineChart, Line, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { api } from '../api/client';

const EMOJI_MAP = {
  1: '😢',
  2: '😔',
  3: '😐',
  4: '🙂',
  5: '😊',
};

export default function MoodTrendsPage({ onNavigateToCheckin }) {
  const [trendsData, setTrendsData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadTrends();
  }, []);

  const loadTrends = async () => {
    setIsLoading(true);
    setError(null);
    try {
      // First get current user profile to resolve user_id
      const profile = await api.getProfile().catch(() => ({ id: 1 }));
      const data = await api.getMoodTrends(profile.id);
      setTrendsData(data);
    } catch (err) {
      setError(err.message || 'Unable to load mood trends. Please check in first.');
    } finally {
      setIsLoading(false);
    }
  };

  const chartData = (trendsData?.weekly_trends || []).map((w) => ({
    name: w.week_label,
    dates: `${w.start_date} - ${w.end_date}`,
    'Avg Mood': w.average_mood,
    Checkins: w.checkins_count,
  }));

  return (
    <div className="tab-pane active" style={{ maxWidth: '800px', margin: '0 auto', padding: '16px' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <h2 style={{ fontSize: '1.5rem', fontWeight: '700', margin: 0 }}>
            30-Day Emotional Trends
          </h2>
          <p style={{ color: 'var(--text-muted, #94a3b8)', fontSize: '0.9rem', margin: '4px 0 0 0' }}>
            Weekly aggregated mood patterns and personal reflections.
          </p>
        </div>
        {onNavigateToCheckin && (
          <button
            className="btn btn-primary"
            onClick={onNavigateToCheckin}
            style={{ padding: '8px 16px', fontSize: '0.9rem' }}
          >
            + Log Today's Mood
          </button>
        )}
      </div>

      {isLoading && (
        <div style={{ textAlign: 'center', padding: '40px', color: '#94a3b8' }}>
          Loading your wellbeing analytics...
        </div>
      )}

      {error && (
        <div style={{ padding: '16px', background: 'rgba(239, 68, 68, 0.15)', border: '1px solid #ef4444', borderRadius: '12px', color: '#fca5a5', marginBottom: '20px' }}>
          {error}
        </div>
      )}

      {!isLoading && !error && trendsData && (
        <>
          {/* Top Metrics Cards */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px', marginBottom: '24px' }}>
            <div className="card" style={{ padding: '20px', borderRadius: '14px', textAlign: 'center' }}>
              <div style={{ fontSize: '0.85rem', color: '#94a3b8', marginBottom: '4px' }}>Overall Average Mood</div>
              <div style={{ fontSize: '2.2rem', fontWeight: '800', color: '#a5b4fc' }}>
                {trendsData.overall_average_mood !== null ? `${trendsData.overall_average_mood} / 5` : 'N/A'}
              </div>
              <div style={{ fontSize: '1.4rem', marginTop: '4px' }}>
                {trendsData.overall_average_mood ? EMOJI_MAP[Math.round(trendsData.overall_average_mood)] || '🌱' : '🌱'}
              </div>
            </div>

            <div className="card" style={{ padding: '20px', borderRadius: '14px', textAlign: 'center' }}>
              <div style={{ fontSize: '0.85rem', color: '#94a3b8', marginBottom: '4px' }}>Total 30-Day Check-ins</div>
              <div style={{ fontSize: '2.2rem', fontWeight: '800', color: '#10b981' }}>
                {trendsData.total_checkins}
              </div>
              <div style={{ fontSize: '0.85rem', color: '#94a3b8', marginTop: '4px' }}>
                Reflections captured
              </div>
            </div>

            <div className="card" style={{ padding: '20px', borderRadius: '14px', textAlign: 'center' }}>
              <div style={{ fontSize: '0.85rem', color: '#94a3b8', marginBottom: '4px' }}>Reporting Consistency</div>
              <div style={{ fontSize: '2.2rem', fontWeight: '800', color: '#f59e0b' }}>
                {Math.min(100, Math.round((trendsData.total_checkins / 30) * 100))}%
              </div>
              <div style={{ fontSize: '0.85rem', color: '#94a3b8', marginTop: '4px' }}>
                30-day tracking rate
              </div>
            </div>
          </div>

          {/* Line Chart Card */}
          <div className="card" style={{ padding: '20px', borderRadius: '16px', marginBottom: '24px' }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: '600', marginBottom: '16px' }}>
              Weekly Average Mood Progression
            </h3>
            {chartData.length > 0 ? (
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 10, right: 20, left: -10, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                    <XAxis dataKey="name" stroke="#94a3b8" />
                    <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} stroke="#94a3b8" />
                    <Tooltip
                      contentStyle={{ background: '#1e293b', border: '1px solid rgba(255,255,255,0.2)', borderRadius: '8px' }}
                      labelStyle={{ color: '#fff', fontWeight: 'bold' }}
                    />
                    <Line
                      type="monotone"
                      dataKey="Avg Mood"
                      stroke="#6366f1"
                      strokeWidth={3}
                      dot={{ r: 6, fill: '#818cf8' }}
                      activeDot={{ r: 8 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div style={{ textAlign: 'center', padding: '30px', color: '#94a3b8' }}>
                No weekly data recorded yet.
              </div>
            )}
          </div>

          {/* Recent Mood Check-in History */}
          <div className="card" style={{ padding: '20px', borderRadius: '16px' }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: '600', marginBottom: '16px' }}>
              Recent Check-in Reflections
            </h3>
            {trendsData.recent_logs && trendsData.recent_logs.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {trendsData.recent_logs.map((log) => (
                  <div
                    key={log.id}
                    style={{
                      padding: '12px 16px',
                      borderRadius: '10px',
                      background: 'rgba(255,255,255,0.03)',
                      border: '1px solid rgba(255,255,255,0.08)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: '12px',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <span style={{ fontSize: '1.8rem' }}>{EMOJI_MAP[log.mood_score] || '🌱'}</span>
                      <div>
                        <div style={{ fontWeight: '600', fontSize: '0.95rem' }}>
                          Mood Score: {log.mood_score} / 5
                        </div>
                        {log.note && (
                          <div style={{ fontSize: '0.85rem', color: '#cbd5e1', marginTop: '2px' }}>
                            "{log.note}"
                          </div>
                        )}
                      </div>
                    </div>
                    <div style={{ fontSize: '0.8rem', color: '#94a3b8', textAlign: 'right' }}>
                      {new Date(log.timestamp).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ textAlign: 'center', padding: '20px', color: '#94a3b8' }}>
                No check-in notes logged in the past 30 days.
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
