import { useState, useEffect, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import api from '../api/client';
import toast from 'react-hot-toast';

export default function Upload() {
    const [sheets, setSheets] = useState([]);
    const [sheetId, setSheetId] = useState('');
    const [files, setFiles] = useState([]);
    const [preview, setPreview] = useState(null);
    const [extracting, setExtracting] = useState(false);
    const [logs, setLogs] = useState([]);
    const [loadingSheets, setLoadingSheets] = useState(true);

    useEffect(() => {
        api.get('/api/sheets/').then((r) => setSheets(r.data)).catch(() => { }).finally(() => setLoadingSheets(false));
    }, []);

    useEffect(() => {
        if (sheetId) loadLogs();
    }, [sheetId]);

    const loadLogs = async () => {
        if (!sheetId) return;
        try {
            const { data } = await api.get(`/api/core/extraction-history/${sheetId}`);
            setLogs(data);
        } catch { /* ignore */ }
    };

    const onDrop = useCallback((accepted) => {
        setFiles((prev) => [...prev, ...accepted]);
    }, []);

    const { getRootProps, getInputProps, isDragActive } = useDropzone({
        onDrop,
        accept: {
            'application/pdf': ['.pdf'],
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
            'text/plain': ['.txt'],
            'image/*': ['.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tiff', '.tif'],
        },
    });

    const removeFile = (idx) => setFiles(files.filter((_, i) => i !== idx));

    const formatSize = (bytes) => {
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / 1048576).toFixed(1)} MB`;
    };

    const extract = async () => {
        if (!sheetId || !files.length) return;
        setExtracting(true);

        const formData = new FormData();
        formData.append('sheet_id', sheetId);
        files.forEach((f) => formData.append('files', f));

        try {
            const { data } = await api.post('/api/core/preview-extract', formData);
            setPreview(data);
            toast.success(`Extracted ${data.total_records} records — review below`);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Extraction failed');
        } finally {
            setExtracting(false);
        }
    };

    const approve = async () => {
        if (!preview) return;
        const cols = preview.column_names || [];
        const corrected = preview.records.map((rec, i) => {
            const row = {};
            cols.forEach((c) => {
                const input = document.querySelector(`[data-row="${i}"][data-col="${c}"]`);
                row[c] = input ? input.value : rec[c] || '';
            });
            return row;
        });

        try {
            const { data } = await api.post('/api/core/preview-approve', {
                preview_id: preview.preview_id,
                corrected_records: corrected,
            });
            toast.success(data.message);
            reset();
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Insert failed');
        }
    };

    const reject = async () => {
        if (!preview) return;
        try {
            await api.post(`/api/core/preview-reject/${preview.preview_id}`);
            toast.success('Preview rejected');
            reset();
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Reject failed');
        }
    };

    const reset = () => {
        setFiles([]);
        setPreview(null);
        loadLogs();
    };

    if (loadingSheets) return <div className="page-loading"><div className="spinner" /></div>;

    return (
        <div className="page">
            <div className="page-header">
                <div>
                    <h1 className="page-title">Upload & Extract</h1>
                    <p className="page-subtitle">Upload documents, AI extracts data, you review and approve</p>
                </div>
            </div>

            <div className="upload-layout">
                <div>
                    <div className="card" style={{ padding: '1rem', marginBottom: '0.75rem' }}>
                        <label className="form-label">Target Sheet</label>
                        <select className="form-select" value={sheetId} onChange={(e) => setSheetId(e.target.value)}>
                            <option value="">Select a sheet...</option>
                            {sheets.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                        </select>
                    </div>

                    <div {...getRootProps()} className={`upload-zone${isDragActive ? ' drag-active' : ''}`}>
                        <input {...getInputProps()} />
                        <h3 style={{ marginBottom: '0.3rem' }}>Drop files here</h3>
                        <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>or click to browse</p>
                        <p style={{ color: 'var(--text-muted)', fontSize: '0.72rem', marginTop: '0.4rem' }}>
                            PDF, DOCX, TXT, PNG, JPG, WEBP, BMP, TIFF
                        </p>
                    </div>

                    {files.length > 0 && (
                        <div style={{ marginTop: '0.75rem' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
                                <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>{files.length} file{files.length > 1 ? 's' : ''} selected</span>
                                <button className="btn btn-sm btn-ghost" onClick={() => setFiles([])}>Clear all</button>
                            </div>
                            {files.map((f, i) => (
                                <div className="file-item" key={i}>
                                    <span className="file-item-name">{f.name}</span>
                                    <span className="file-item-size">{formatSize(f.size)}</span>
                                    <button className="btn btn-sm btn-ghost" onClick={() => removeFile(i)} style={{ color: 'var(--red)' }}>&times;</button>
                                </div>
                            ))}
                            <button className="btn btn-primary btn-full" style={{ marginTop: '0.75rem' }} disabled={!sheetId || extracting} onClick={extract}>
                                {extracting ? 'Extracting...' : 'Extract & Preview'}
                            </button>
                        </div>
                    )}
                </div>

                <div>
                    {preview ? (
                        <PreviewPanel preview={preview} onApprove={approve} onReject={reject} />
                    ) : (
                        <div className="card" style={{ padding: '1rem' }}>
                            <h3 style={{ fontSize: '0.9rem', marginBottom: '0.6rem' }}>Recent Uploads</h3>
                            {!sheetId ? (
                                <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>Select a sheet to see history</p>
                            ) : logs.length === 0 ? (
                                <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>No extraction history yet</p>
                            ) : (
                                logs.map((l, i) => (
                                    <div className="file-item" key={i}>
                                        <span className="file-item-name">{l.filename}</span>
                                        <span className="file-item-size">
                                            {l.record_count} records {l.had_corrections ? '(edited)' : ''}
                                        </span>
                                        <span className={`status-badge status-${l.status === 'approved' ? 'success' : l.status === 'rejected' ? 'error' : 'pending'}`}>{l.status}</span>
                                    </div>
                                ))
                            )}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

function PreviewPanel({ preview, onApprove, onReject }) {
    const cols = preview.column_names || [];
    const records = preview.records || [];
    const confidence = preview.confidence_scores || [];
    const validation = preview.validation_results || [];
    const dupes = preview.fuzzy_duplicates || {};
    const hasDupes = Object.keys(dupes).length > 0;

    return (
        <div className="card" style={{ padding: '1.2rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                <div>
                    <h3 style={{ fontSize: '0.9rem' }}>Extraction Preview</h3>
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>
                        {records.length} records from {preview.sheet_name} — edit before inserting
                    </p>
                </div>
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                    <button className="btn btn-primary btn-sm" onClick={onApprove}>Approve & Insert</button>
                    <button className="btn btn-sm btn-ghost" style={{ color: 'var(--red)' }} onClick={onReject}>Reject</button>
                </div>
            </div>

            {hasDupes && (
                <div style={{ padding: '0.5rem 0.75rem', background: 'rgba(234,179,8,0.06)', borderRadius: 6, borderLeft: '3px solid var(--amber)', marginBottom: '0.75rem', fontSize: '0.8rem' }}>
                    <strong>{Object.keys(dupes).length} potential duplicate(s)</strong> found — highlighted below
                </div>
            )}

            <div style={{ overflowX: 'auto', maxHeight: 450, overflowY: 'auto' }}>
                <table className="data-table">
                    <thead>
                        <tr>
                            <th>#</th>
                            {cols.map((c) => <th key={c}>{c}</th>)}
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        {records.map((rec, i) => {
                            const isDupe = dupes[String(i)];
                            return (
                                <tr key={i} style={isDupe ? { background: 'rgba(234,179,8,0.04)' } : {}}>
                                    <td>{i + 1}</td>
                                    {cols.map((c) => {
                                        const val = rec[c] || '';
                                        const conf = (confidence[i] || {})[c];
                                        const confPct = conf !== undefined ? Math.round(conf * 100) : null;
                                        const confColor = confPct === null ? '' : confPct >= 80 ? 'var(--green)' : confPct >= 50 ? 'var(--amber)' : 'var(--red)';
                                        const valRes = (validation[i] || {})[c] || [];
                                        const hasErr = valRes.some((v) => !v.passed && v.severity === 'error');
                                        const hasWarn = valRes.some((v) => !v.passed && v.severity === 'warning');
                                        const borderStyle = hasErr ? '1px solid var(--red)' : hasWarn ? '1px solid var(--amber)' : undefined;
                                        return (
                                            <td key={c}>
                                                <input className="preview-input" data-row={i} data-col={c} defaultValue={val} style={borderStyle ? { border: borderStyle } : {}} />
                                                {confPct !== null && <span className="conf-badge" style={{ color: confColor }}>{confPct}%</span>}
                                            </td>
                                        );
                                    })}
                                    <td>
                                        {isDupe ? (
                                            <span className="status-badge status-warning">~{Math.round(isDupe.similarity * 100)}% match</span>
                                        ) : (
                                            <span className="status-badge status-success">New</span>
                                        )}
                                    </td>
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>

            <div style={{ display: 'flex', gap: '1rem', marginTop: '0.75rem', fontSize: '0.72rem', color: 'var(--text-muted)', flexWrap: 'wrap' }}>
                <span style={{ color: 'var(--green)' }}>High confidence (&ge;80%)</span>
                <span style={{ color: 'var(--amber)' }}>Medium (50-79%)</span>
                <span style={{ color: 'var(--red)' }}>Low (&lt;50%)</span>
            </div>
        </div>
    );
}
