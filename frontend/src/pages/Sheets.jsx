import { useState, useEffect } from 'react';
import api from '../api/client';
import toast from 'react-hot-toast';

export default function Sheets() {
    const [sheets, setSheets] = useState([]);
    const [loading, setLoading] = useState(true);
    const [showCreate, setShowCreate] = useState(false);
    const [showDetail, setShowDetail] = useState(null);
    const [showRules, setShowRules] = useState(null);
    const [serviceEmail, setServiceEmail] = useState('');

    const load = async () => {
        try {
            const [sheetsRes, configRes] = await Promise.all([
                api.get('/api/sheets/'),
                api.get('/api/config/service-account'),
            ]);
            setSheets(sheetsRes.data);
            setServiceEmail(configRes.data.email || '');
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Failed to load sheets');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { load(); }, []);

    const deleteSheet = async (id) => {
        if (!confirm('Delete this sheet and all its data?')) return;
        try {
            await api.delete(`/api/sheets/${id}`);
            toast.success('Sheet deleted');
            load();
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Delete failed');
        }
    };

    if (loading) return <div className="page-loading"><div className="spinner" /><span>Loading sheets...</span></div>;

    return (
        <div className="page">
            <div className="page-header">
                <div>
                    <h1 className="page-title">Sheets</h1>
                    <p className="page-subtitle">Create and manage your Google Sheet schemas</p>
                </div>
                <button className="btn btn-primary" onClick={() => setShowCreate(true)}>
                    New Sheet
                </button>
            </div>

            {sheets.length === 0 ? (
                <div className="empty-state card">
                    <h3>No sheets yet</h3>
                    <p>Create your first sheet to start extracting data from documents</p>
                </div>
            ) : (
                <div className="cards-grid">
                    {sheets.map((s) => (
                        <div className="sheet-card card" key={s.id}>
                            <div className="sheet-card-header">
                                <h3>{s.name}</h3>
                                <span className="sheet-badge">{s.columns.length} cols</span>
                            </div>
                            <p className="sheet-desc">{s.description || 'No description'}</p>
                            <div className="sheet-meta">
                                <span>{new Date(s.created_at).toLocaleDateString()}</span>
                                <span>{s.tab_name}</span>
                            </div>
                            <div className="sheet-actions">
                                <button className="btn btn-sm btn-secondary" onClick={() => setShowDetail(s)}>View</button>
                                <button className="btn btn-sm btn-secondary" onClick={() => setShowRules(s)}>Rules</button>
                                <button className="btn btn-sm btn-danger" onClick={() => deleteSheet(s.id)}>Delete</button>
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {showCreate && <CreateSheetModal serviceEmail={serviceEmail} onClose={() => setShowCreate(false)} onCreated={() => { setShowCreate(false); load(); }} />}
            {showDetail && <DetailModal sheet={showDetail} onClose={() => setShowDetail(null)} />}
            {showRules && <RulesModal sheet={showRules} onClose={() => setShowRules(null)} />}
        </div>
    );
}

function CreateSheetModal({ serviceEmail, onClose, onCreated }) {
    const [form, setForm] = useState({ name: '', description: '', google_sheet_id: '', tab_name: 'Sheet1' });
    const [columns, setColumns] = useState([{ name: '', description: '', is_required: false }]);
    const [error, setError] = useState('');
    const [saving, setSaving] = useState(false);

    const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

    const updateCol = (i, field, val) => {
        const copy = [...columns];
        copy[i] = { ...copy[i], [field]: val };
        setColumns(copy);
    };

    const submit = async (e) => {
        e.preventDefault();
        const validCols = columns.filter((c) => c.name.trim());
        if (!validCols.length) { setError('Add at least one column'); return; }

        setSaving(true);
        try {
            await api.post('/api/sheets/', {
                ...form,
                columns: validCols.map((c, i) => ({ ...c, order: i })),
            });
            toast.success('Sheet created');
            onCreated();
        } catch (err) {
            setError(err.response?.data?.detail || 'Failed to create');
        } finally {
            setSaving(false);
        }
    };

    return (
        <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
            <div className="modal">
                <div className="modal-header">
                    <h2>Create New Sheet</h2>
                    <button className="btn-icon" onClick={onClose}>&times;</button>
                </div>
                <form onSubmit={submit}>
                    <div className="form-group">
                        <label className="form-label">Sheet Name</label>
                        <input className="form-input" placeholder="e.g. Student Records" value={form.name} onChange={update('name')} required />
                    </div>
                    <div className="form-group">
                        <label className="form-label">Description</label>
                        <textarea className="form-textarea" placeholder="What data will this sheet contain?" rows={2} value={form.description} onChange={update('description')} />
                    </div>
                    <div className="form-group">
                        <label className="form-label">Google Sheet ID</label>
                        <input className="form-input" placeholder="Paste the ID from your Google Sheet URL" value={form.google_sheet_id} onChange={update('google_sheet_id')} required />
                        <div className="form-help">
                            <strong>How to find it:</strong> Open your Google Sheet, copy the long ID from the URL between <code>/d/</code> and <code>/edit</code>.
                            {serviceEmail && <><br /><br /><strong>Important:</strong> Share your sheet with <code>{serviceEmail}</code> (Editor access).</>}
                        </div>
                    </div>
                    <div className="form-group">
                        <label className="form-label">Tab Name</label>
                        <input className="form-input" value={form.tab_name} onChange={update('tab_name')} />
                    </div>

                    <div className="section-header" style={{ marginTop: '1rem' }}>
                        <h3>Columns</h3>
                        <button type="button" className="btn btn-sm btn-secondary" onClick={() => setColumns([...columns, { name: '', description: '', is_required: false }])}>
                            Add Column
                        </button>
                    </div>

                    {columns.map((col, i) => (
                        <div className="column-row" key={i}>
                            <input className="form-input" placeholder="Column name" value={col.name} onChange={(e) => updateCol(i, 'name', e.target.value)} required />
                            <input className="form-input" placeholder="Description (for AI)" value={col.description} onChange={(e) => updateCol(i, 'description', e.target.value)} />
                            <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: '0.75rem', color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
                                <input type="checkbox" checked={col.is_required} onChange={(e) => updateCol(i, 'is_required', e.target.checked)} /> Req
                            </label>
                            {columns.length > 1 && (
                                <button type="button" className="btn-icon" style={{ color: 'var(--red)', borderColor: 'rgba(239,68,68,0.2)', width: 26, height: 26, fontSize: '0.8rem' }}
                                    onClick={() => setColumns(columns.filter((_, j) => j !== i))}>&times;</button>
                            )}
                        </div>
                    ))}

                    {error && <div className="form-error" style={{ marginTop: '0.5rem' }}>{error}</div>}
                    <button className="btn btn-primary btn-full" style={{ marginTop: '1rem' }} disabled={saving}>
                        {saving ? 'Creating...' : 'Create Sheet'}
                    </button>
                </form>
            </div>
        </div>
    );
}

function DetailModal({ sheet, onClose }) {
    return (
        <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
            <div className="modal">
                <div className="modal-header">
                    <h2>{sheet.name}</h2>
                    <button className="btn-icon" onClick={onClose}>&times;</button>
                </div>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: '0.8rem' }}>{sheet.description || 'No description'}</p>
                <div style={{ display: 'flex', gap: '1rem', fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
                    <span><strong>Sheet ID:</strong> {sheet.google_sheet_id}</span>
                    <span><strong>Tab:</strong> {sheet.tab_name}</span>
                </div>
                <table className="data-table">
                    <thead><tr><th>#</th><th>Name</th><th>Description</th><th>Required</th></tr></thead>
                    <tbody>
                        {sheet.columns.map((c, i) => (
                            <tr key={c.id}><td>{i + 1}</td><td>{c.name}</td><td>{c.description || '—'}</td><td>{c.is_required ? 'Yes' : '—'}</td></tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
}

function RulesModal({ sheet, onClose }) {
    const [rules, setRules] = useState([]);
    const [loading, setLoading] = useState(true);
    const [form, setForm] = useState({ column_id: '', rule_type: 'regex', error_message: 'Validation failed', severity: 'error' });
    const [config, setConfig] = useState({});

    const loadRules = async () => {
        try {
            const { data } = await api.get(`/api/core/validation-rules/${sheet.id}`);
            setRules(data);
            if (sheet.columns.length && !form.column_id) {
                setForm((f) => ({ ...f, column_id: String(sheet.columns[0].id) }));
            }
        } catch { /* ignore */ } finally { setLoading(false); }
    };

    useEffect(() => { loadRules(); }, [sheet.id]);

    const addRule = async () => {
        const ruleConfig = buildConfig(form.rule_type, config);
        if (!ruleConfig) { toast.error('Fill in the rule configuration'); return; }
        try {
            await api.post(`/api/core/validation-rules/${sheet.id}`, {
                column_id: parseInt(form.column_id),
                rule_type: form.rule_type,
                rule_config: ruleConfig,
                error_message: form.error_message || 'Validation failed',
                severity: form.severity,
            });
            toast.success('Rule added');
            setConfig({});
            loadRules();
        } catch (err) { toast.error(err.response?.data?.detail || 'Failed'); }
    };

    const toggleRule = async (rule) => {
        try {
            await api.put(`/api/core/validation-rules/${rule.id}`, { is_active: !rule.is_active });
            loadRules();
        } catch (err) { toast.error(err.response?.data?.detail || 'Failed'); }
    };

    const deleteRule = async (id) => {
        if (!confirm('Delete this rule?')) return;
        try {
            await api.delete(`/api/core/validation-rules/${id}`);
            toast.success('Rule deleted');
            loadRules();
        } catch (err) { toast.error(err.response?.data?.detail || 'Failed'); }
    };

    return (
        <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
            <div className="modal" style={{ maxWidth: 620 }}>
                <div className="modal-header">
                    <h2>Validation Rules — {sheet.name}</h2>
                    <button className="btn-icon" onClick={onClose}>&times;</button>
                </div>

                {loading ? <div className="page-loading"><div className="spinner" /></div> : (
                    <>
                        {rules.length === 0 && <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '0.75rem' }}>No rules yet — add one below</p>}
                        {rules.map((r) => (
                            <div className="rule-card card" key={r.id}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                                    <div>
                                        <span className={`status-badge ${r.severity === 'error' ? 'status-error' : 'status-warning'}`}>{r.severity}</span>
                                        <strong style={{ marginLeft: 6 }}>{r.column_name}</strong>
                                        <span style={{ marginLeft: 6, color: 'var(--text-muted)', fontSize: '0.78rem' }}>— {r.rule_type}</span>
                                    </div>
                                    <div style={{ display: 'flex', gap: 4 }}>
                                        <button className="btn btn-sm btn-ghost" onClick={() => toggleRule(r)}>{r.is_active ? 'Active' : 'Inactive'}</button>
                                        <button className="btn btn-sm btn-ghost" style={{ color: 'var(--red)' }} onClick={() => deleteRule(r.id)}>Delete</button>
                                    </div>
                                </div>
                                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{formatConfig(r.rule_type, r.rule_config)}</div>
                                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: 2 }}>{r.error_message}</div>
                            </div>
                        ))}

                        <div className="card" style={{ padding: '1rem', marginTop: '0.75rem' }}>
                            <h4 style={{ marginBottom: '0.6rem', fontSize: '0.88rem' }}>Add Rule</h4>
                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                                <div>
                                    <label className="form-label">Column</label>
                                    <select className="form-select" value={form.column_id} onChange={(e) => setForm({ ...form, column_id: e.target.value })}>
                                        {sheet.columns.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                                    </select>
                                </div>
                                <div>
                                    <label className="form-label">Type</label>
                                    <select className="form-select" value={form.rule_type} onChange={(e) => { setForm({ ...form, rule_type: e.target.value }); setConfig({}); }}>
                                        <option value="regex">Regex</option>
                                        <option value="range">Numeric Range</option>
                                        <option value="enum">Allowed Values</option>
                                        <option value="length">String Length</option>
                                        <option value="type">Data Type</option>
                                    </select>
                                </div>
                            </div>
                            <RuleConfigFields type={form.rule_type} config={config} setConfig={setConfig} />
                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', marginTop: '0.5rem' }}>
                                <div>
                                    <label className="form-label">Error Message</label>
                                    <input className="form-input" value={form.error_message} onChange={(e) => setForm({ ...form, error_message: e.target.value })} />
                                </div>
                                <div>
                                    <label className="form-label">Severity</label>
                                    <select className="form-select" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>
                                        <option value="error">Error (blocks insert)</option>
                                        <option value="warning">Warning (advisory)</option>
                                    </select>
                                </div>
                            </div>
                            <button className="btn btn-primary btn-full" style={{ marginTop: '0.6rem' }} onClick={addRule}>Add Validation Rule</button>
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}

function RuleConfigFields({ type, config, setConfig }) {
    const upd = (k) => (e) => setConfig({ ...config, [k]: e.target.value });

    if (type === 'regex') return <div style={{ marginTop: '0.5rem' }}><label className="form-label">Pattern</label><input className="form-input" placeholder="^[A-Z].*" value={config.pattern || ''} onChange={upd('pattern')} /></div>;
    if (type === 'range') return <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem' }}><div style={{ flex: 1 }}><label className="form-label">Min</label><input className="form-input" type="number" value={config.min || ''} onChange={upd('min')} /></div><div style={{ flex: 1 }}><label className="form-label">Max</label><input className="form-input" type="number" value={config.max || ''} onChange={upd('max')} /></div></div>;
    if (type === 'enum') return <div style={{ marginTop: '0.5rem' }}><label className="form-label">Allowed Values (comma-separated)</label><input className="form-input" placeholder="Pass, Fail, Pending" value={config.values || ''} onChange={upd('values')} /></div>;
    if (type === 'length') return <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem' }}><div style={{ flex: 1 }}><label className="form-label">Min Length</label><input className="form-input" type="number" value={config.min || ''} onChange={upd('min')} /></div><div style={{ flex: 1 }}><label className="form-label">Max Length</label><input className="form-input" type="number" value={config.max || ''} onChange={upd('max')} /></div></div>;
    if (type === 'type') return <div style={{ marginTop: '0.5rem' }}><label className="form-label">Expected Type</label><select className="form-select" value={config.expected || 'number'} onChange={upd('expected')}><option value="number">Number</option><option value="email">Email</option><option value="phone">Phone</option><option value="date">Date</option></select></div>;
    return null;
}

function buildConfig(type, config) {
    if (type === 'regex') return config.pattern ? { pattern: config.pattern } : null;
    if (type === 'range') { if (!config.min && !config.max) return null; const c = {}; if (config.min) c.min = parseFloat(config.min); if (config.max) c.max = parseFloat(config.max); return c; }
    if (type === 'enum') return config.values ? { values: config.values.split(',').map(s => s.trim()).filter(Boolean) } : null;
    if (type === 'length') { if (!config.min && !config.max) return null; const c = {}; if (config.min) c.min = parseInt(config.min); if (config.max) c.max = parseInt(config.max); return c; }
    if (type === 'type') return config.expected ? { expected: config.expected } : null;
    return null;
}

function formatConfig(type, cfg) {
    if (!cfg) return '';
    if (type === 'regex') return `Pattern: ${cfg.pattern || ''}`;
    if (type === 'range') return `Range: ${cfg.min ?? '-∞'} to ${cfg.max ?? '∞'}`;
    if (type === 'enum') return `Values: ${(cfg.values || []).join(', ')}`;
    if (type === 'length') return `Length: ${cfg.min ?? 0} to ${cfg.max ?? '∞'} chars`;
    if (type === 'type') return `Expected: ${cfg.expected || ''}`;
    return JSON.stringify(cfg);
}
