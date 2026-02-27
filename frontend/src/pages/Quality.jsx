import { useState, useEffect } from 'react';
import api from '../api/client';
import toast from 'react-hot-toast';

export default function Quality() {
    const [sheets, setSheets] = useState([]);
    const [sheetId, setSheetId] = useState('');
    const [loading, setLoading] = useState(true);
    const [data, setData] = useState(null);
    const [analyzing, setAnalyzing] = useState(false);

    useEffect(() => {
        api.get('/api/sheets/').then(r => setSheets(r.data)).catch(() => { }).finally(() => setLoading(false));
    }, []);

    const analyze = async (id) => {
        setSheetId(id);
        setData(null);
        setAnalyzing(true);
        try {
            const { data: result } = await api.get(`/api/core/data-quality/${id}`);
            setData(result);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Analysis failed');
        } finally {
            setAnalyzing(false);
        }
    };

    if (loading) return <div className="page-loading"><div className="spinner" /></div>;

    return (
        <div className="page">
            <div className="page-header">
                <div>
                    <h1 className="page-title">Data Quality</h1>
                    <p className="page-subtitle">Analyze completeness, uniqueness, and issues</p>
                </div>
                <select className="form-select" style={{ width: 220 }} value={sheetId} onChange={e => e.target.value && analyze(e.target.value)}>
                    <option value="">Select a sheet...</option>
                    {sheets.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
            </div>

            {analyzing && <div className="page-loading"><div className="spinner-lg" /><span>Analyzing data quality...</span></div>}

            {!data && !analyzing && (
                <div className="empty-state card">
                    <h3>Select a sheet to analyze</h3>
                    <p>Choose a sheet to see its data quality report</p>
                </div>
            )}

            {data && !data.record_count && (
                <div className="empty-state card"><h3>No records found</h3></div>
            )}

            {data && data.record_count > 0 && (
                <>
                    {/* Overall Score */}
                    <div className="card" style={{ padding: '2rem', textAlign: 'center', marginBottom: '1rem' }}>
                        <h3 style={{ marginBottom: '0.75rem' }}>Overall Quality — {data.sheet_name}</h3>
                        <QualityRing value={data.overall_completeness || 0} />
                        <div style={{ marginTop: '0.4rem', fontWeight: 600, color: qualityColor(data.overall_completeness) }}>
                            {qualityLabel(data.overall_completeness)}
                        </div>
                        <div style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginTop: '0.2rem' }}>
                            {data.record_count} records across {Object.keys(data.column_stats || {}).length} columns
                        </div>
                    </div>

                    {/* Column Stats */}
                    <div className="card" style={{ padding: '1.2rem', marginBottom: '1rem' }}>
                        <h3 style={{ fontSize: '0.9rem', marginBottom: '0.75rem' }}>Column Analysis</h3>
                        <div className="quality-columns-grid">
                            {Object.entries(data.column_stats || {}).map(([col, s]) => {
                                const pct = s.completeness_pct;
                                const color = qualityColor(pct);
                                return (
                                    <div className="card" style={{ padding: '0.8rem' }} key={col}>
                                        <div style={{ fontWeight: 600, fontSize: '0.85rem', marginBottom: '0.4rem' }}>{col}</div>
                                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
                                            <span>Completeness</span>
                                            <span style={{ color, fontWeight: 600 }}>{pct}%</span>
                                        </div>
                                        <div style={{ height: 5, background: 'rgba(255,255,255,0.05)', borderRadius: 3, overflow: 'hidden', marginBottom: '0.4rem' }}>
                                            <div style={{ height: '100%', width: `${pct}%`, background: color, borderRadius: 3 }} />
                                        </div>
                                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                                            <span>{s.filled} filled</span>
                                            <span>{s.empty} empty</span>
                                        </div>
                                        <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.15rem' }}>
                                            {s.unique_count} unique ({s.unique_pct}%)
                                        </div>
                                    </div>
                                );
                            })}
                        </div>
                    </div>

                    {/* Issues */}
                    {(data.issues || []).length > 0 ? (
                        <div className="card" style={{ padding: '1.2rem' }}>
                            <h3 style={{ fontSize: '0.9rem', marginBottom: '0.6rem' }}>Issues Found ({data.issues.length})</h3>
                            <div className="findings-list">
                                {data.issues.map((issue, i) => (
                                    <div className="finding-card card" key={i}>
                                        <div className="finding-icon">{i + 1}</div>
                                        <div>
                                            <h4>{issue.column}</h4>
                                            <p>{issue.detail}</p>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    ) : (
                        <div className="card" style={{ padding: '1.2rem', textAlign: 'center' }}>
                            <h3 style={{ fontSize: '0.9rem' }}>No issues detected</h3>
                        </div>
                    )}
                </>
            )}
        </div>
    );
}

function QualityRing({ value }) {
    const color = qualityColor(value);
    return (
        <div className="quality-ring" style={{ margin: '0 auto', width: 120, height: 120 }}>
            <svg viewBox="0 0 36 36">
                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="2.5" />
                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke={color} strokeWidth="2.5" strokeDasharray={`${value}, 100`} strokeLinecap="round" />
            </svg>
            <div className="quality-ring-value">{value}%</div>
        </div>
    );
}

function qualityColor(pct) {
    if (pct >= 80) return 'var(--green)';
    if (pct >= 50) return 'var(--amber)';
    return 'var(--red)';
}

function qualityLabel(pct) {
    if (pct >= 80) return 'Good';
    if (pct >= 50) return 'Needs Attention';
    return 'Poor';
}
