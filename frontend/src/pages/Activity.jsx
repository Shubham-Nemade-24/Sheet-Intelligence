import { useState, useEffect } from 'react';
import api from '../api/client';
import toast from 'react-hot-toast';

export default function Activity() {
    const [stats, setStats] = useState({});
    const [logs, setLogs] = useState([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState('');

    const load = async (category = '') => {
        try {
            const url = category ? `/api/core/activity?limit=50&category=${category}` : '/api/core/activity?limit=50';
            const [statsRes, logsRes] = await Promise.all([
                api.get('/api/core/activity/stats'),
                api.get(url),
            ]);
            setStats(statsRes.data);
            setLogs(logsRes.data);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Failed to load activity');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { load(); }, []);

    const handleFilter = (cat) => {
        setFilter(cat);
        load(cat);
    };

    if (loading) return <div className="page-loading"><div className="spinner" /></div>;

    const statusColors = {
        success: 'var(--green)',
        failed: 'var(--red)',
        warning: 'var(--amber)',
    };

    return (
        <div className="page">
            <div className="page-header">
                <div>
                    <h1 className="page-title">Activity</h1>
                    <p className="page-subtitle">Your system activity history</p>
                </div>
                <select className="form-select" style={{ width: 160 }} value={filter} onChange={e => handleFilter(e.target.value)}>
                    <option value="">All Categories</option>
                    <option value="document">Document</option>
                    <option value="analytics">Analytics</option>
                    <option value="system">System</option>
                    <option value="auth">Auth</option>
                </select>
            </div>

            <div className="metrics-row">
                <div className="metric-card card">
                    <div className="metric-value">{stats.total_activities || 0}</div>
                    <div className="metric-label">Total Activities</div>
                </div>
                <div className="metric-card card">
                    <div className="metric-value">{stats.this_week || 0}</div>
                    <div className="metric-label">This Week</div>
                </div>
                <div className="metric-card card">
                    <div className="metric-value">{(stats.by_category || {}).document || 0}</div>
                    <div className="metric-label">Uploads</div>
                </div>
                <div className="metric-card card">
                    <div className="metric-value">{(stats.by_category || {}).analytics || 0}</div>
                    <div className="metric-label">Reports</div>
                </div>
            </div>

            <div className="card" style={{ padding: '1.2rem' }}>
                {logs.length === 0 ? (
                    <div className="empty-state">
                        <h3>No activity yet</h3>
                        <p>Your actions will appear here</p>
                    </div>
                ) : (
                    logs.map((l, i) => {
                        const time = l.created_at ? new Date(l.created_at).toLocaleString() : '';
                        const color = statusColors[l.status] || 'var(--text-muted)';
                        return (
                            <div className="timeline-item" key={i}>
                                <div className="timeline-dot" style={{ background: color }} />
                                <div className="timeline-content">
                                    <div className="timeline-header">
                                        <span className="timeline-action">{l.action.replace(/_/g, ' ')}</span>
                                        <span className="timeline-time">{time}</span>
                                    </div>
                                    <p className="timeline-desc">{l.description}</p>
                                    <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', marginTop: '0.2rem' }}>
                                        {l.resource_name && <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{l.resource_name}</span>}
                                        <span className={`status-badge status-${l.status === 'success' ? 'success' : l.status === 'failed' ? 'error' : 'pending'}`}>{l.status}</span>
                                    </div>
                                </div>
                            </div>
                        );
                    })
                )}
            </div>
        </div>
    );
}
