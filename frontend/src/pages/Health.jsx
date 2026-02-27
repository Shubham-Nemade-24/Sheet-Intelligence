import { useState, useEffect } from 'react';
import api from '../api/client';
import toast from 'react-hot-toast';

export default function Health() {
    const [health, setHealth] = useState(null);
    const [loading, setLoading] = useState(true);

    const load = async () => {
        try {
            const { data } = await api.get('/api/core/health');
            setHealth(data);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Failed to load health data');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { load(); }, []);

    if (loading) return <div className="page-loading"><div className="spinner" /></div>;
    if (!health) return <div className="page"><div className="empty-state card"><h3>Could not load health data</h3></div></div>;

    const fileTypes = Object.entries(health.file_types || {});
    const fileTotal = fileTypes.reduce((s, [, c]) => s + c, 0);
    const daily = health.daily_uploads || [];
    const maxDaily = Math.max(...daily.map(d => d.count), 1);

    return (
        <div className="page">
            <div className="page-header">
                <div>
                    <h1 className="page-title">System Health</h1>
                    <p className="page-subtitle">Monitor performance and usage</p>
                </div>
                <button className="btn btn-secondary" onClick={load}>Refresh</button>
            </div>

            <div className="metrics-row">
                <div className="metric-card card">
                    <div className="metric-value">{health.total_sheets || 0}</div>
                    <div className="metric-label">Total Sheets</div>
                </div>
                <div className="metric-card card">
                    <div className="metric-value">{health.total_uploads || 0}</div>
                    <div className="metric-label">Total Uploads</div>
                </div>
                <div className="metric-card card">
                    <div className="metric-value">{health.total_records_inserted || 0}</div>
                    <div className="metric-label">Records Inserted</div>
                </div>
                <div className="metric-card card">
                    <div className="metric-value">{health.total_reports || 0}</div>
                    <div className="metric-label">Reports Generated</div>
                </div>
            </div>

            <div className="health-grid">
                {/* Success Rate */}
                <div className="card" style={{ padding: '1.5rem', textAlign: 'center' }}>
                    <h3 style={{ marginBottom: '0.75rem', fontSize: '0.9rem' }}>Upload Success Rate</h3>
                    <RingChart value={health.success_rate || 0} color="var(--accent)" />
                    <div style={{ marginTop: '0.4rem', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                        {health.success_uploads || 0} success &middot; {health.failed_uploads || 0} failed
                    </div>
                </div>

                {/* Extraction Accuracy */}
                <div className="card" style={{ padding: '1.5rem', textAlign: 'center' }}>
                    <h3 style={{ marginBottom: '0.75rem', fontSize: '0.9rem' }}>AI Extraction Accuracy</h3>
                    <RingChart value={health.extraction_accuracy || 0} color="var(--green)" />
                    <div style={{ marginTop: '0.4rem', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                        Reviewed: {health.previews_total || 0} &middot; Corrected: {health.previews_corrected || 0}
                    </div>
                </div>

                {/* Weekly */}
                <div className="card" style={{ padding: '1.5rem', textAlign: 'center' }}>
                    <h3 style={{ marginBottom: '0.75rem', fontSize: '0.9rem' }}>This Week</h3>
                    <div className="metric-value" style={{ fontSize: '2.5rem', margin: '1rem 0' }}>{health.uploads_this_week || 0}</div>
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>Uploads this week</div>
                </div>

                {/* File Types */}
                <div className="card" style={{ padding: '1.5rem' }}>
                    <h3 style={{ marginBottom: '0.75rem', fontSize: '0.9rem' }}>File Types Processed</h3>
                    {fileTypes.length === 0 ? (
                        <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>No files processed yet</p>
                    ) : (
                        fileTypes.map(([type, count]) => {
                            const pct = Math.round(count / fileTotal * 100);
                            return (
                                <div key={type} style={{ marginBottom: '0.5rem' }}>
                                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', marginBottom: '0.2rem' }}>
                                        <span>{type || 'unknown'}</span>
                                        <span style={{ color: 'var(--text-muted)' }}>{count} ({pct}%)</span>
                                    </div>
                                    <div style={{ height: 5, background: 'rgba(255,255,255,0.05)', borderRadius: 3, overflow: 'hidden' }}>
                                        <div style={{ height: '100%', width: `${pct}%`, background: 'var(--accent)', borderRadius: 3, transition: 'width 0.4s' }} />
                                    </div>
                                </div>
                            );
                        })
                    )}
                </div>

                {/* Daily Uploads */}
                <div className="card" style={{ padding: '1.5rem', gridColumn: 'span 2' }}>
                    <h3 style={{ marginBottom: '0.75rem', fontSize: '0.9rem' }}>Daily Upload Trend</h3>
                    {daily.length === 0 ? (
                        <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>No data</p>
                    ) : (
                        <div style={{ display: 'flex', gap: '4px', alignItems: 'flex-end', height: 100 }}>
                            {daily.map((d, i) => {
                                const h = Math.max(d.count / maxDaily * 100, 4);
                                return (
                                    <div key={i} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 3 }}>
                                        <div style={{ width: '100%', height: `${h}px`, background: 'var(--accent)', borderRadius: '3px 3px 0 0', minWidth: 16, opacity: 0.75 }} />
                                        <span style={{ fontSize: '0.6rem', color: 'var(--text-muted)' }}>{d.date.slice(5)}</span>
                                    </div>
                                );
                            })}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

function RingChart({ value, color }) {
    return (
        <div className="quality-ring" style={{ margin: '0 auto' }}>
            <svg viewBox="0 0 36 36">
                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="2.5" />
                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke={color} strokeWidth="2.5" strokeDasharray={`${value}, 100`} strokeLinecap="round" />
            </svg>
            <div className="quality-ring-value">{value}%</div>
        </div>
    );
}
