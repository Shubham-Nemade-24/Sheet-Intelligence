import { useState, useEffect } from 'react';
import api from '../api/client';
import toast from 'react-hot-toast';
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, LineElement, PointElement, ArcElement, Tooltip, Legend } from 'chart.js';
import { Bar, Line, Doughnut, Pie } from 'react-chartjs-2';

ChartJS.register(CategoryScale, LinearScale, BarElement, LineElement, PointElement, ArcElement, Tooltip, Legend);

const COLORS = ['rgba(99,102,241,0.85)', 'rgba(168,85,247,0.85)', 'rgba(236,72,153,0.85)', 'rgba(6,182,212,0.85)', 'rgba(16,185,129,0.85)', 'rgba(245,158,11,0.85)', 'rgba(239,68,68,0.85)', 'rgba(59,130,246,0.85)'];

export default function Dashboard() {
    const [sheets, setSheets] = useState([]);
    const [sheetId, setSheetId] = useState('');
    const [loading, setLoading] = useState(true);
    const [report, setReport] = useState(null);
    const [records, setRecords] = useState([]);
    const [sheetName, setSheetName] = useState('');
    const [tab, setTab] = useState('charts');
    const [customPrompt, setCustomPrompt] = useState('');
    const [customReport, setCustomReport] = useState(null);
    const [customLoading, setCustomLoading] = useState(false);
    const [history, setHistory] = useState([]);
    const [forecastCol, setForecastCol] = useState('');
    const [forecastPeriods, setForecastPeriods] = useState(3);
    const [forecastResult, setForecastResult] = useState(null);

    useEffect(() => {
        api.get('/api/sheets/').then(r => setSheets(r.data)).catch(() => { }).finally(() => setLoading(false));
    }, []);

    const loadReport = async (id) => {
        setSheetId(id);
        setReport(null);
        setCustomReport(null);
        setForecastResult(null);
        setTab('charts');

        try {
            const [dataRes, analyticsRes] = await Promise.all([
                api.get(`/api/visualization/data/${id}`),
                api.get(`/api/visualization/analytics/${id}`),
            ]);
            setReport(analyticsRes.data.analysis || {});
            setRecords(dataRes.data.records || []);
            setSheetName(dataRes.data.sheet_name || 'Sheet');
            loadHistory(id);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Failed to load report');
        }
    };

    const loadHistory = async (id) => {
        try {
            const { data } = await api.get(`/api/visualization/reports/${id}`);
            setHistory(data);
        } catch { /* ignore */ }
    };

    const generateCustom = async () => {
        if (!customPrompt.trim() || !sheetId) return;
        setCustomLoading(true);
        try {
            const { data } = await api.post(`/api/visualization/custom-report/${sheetId}`, { requirement: customPrompt });
            setCustomReport(data.analysis || {});
            toast.success('Custom report generated');
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Failed');
        } finally {
            setCustomLoading(false);
        }
    };

    const saveReport = async (reportData, title, type = 'full') => {
        try {
            const { data } = await api.post(`/api/visualization/report/${sheetId}/save`, {
                report_type: type,
                title,
                report_data: reportData,
            });
            toast.success(`Report saved (ID: ${data.id})`);
            loadHistory(sheetId);
            return data.id;
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Save failed');
            return null;
        }
    };

    const downloadPdf = async (reportId) => {
        try {
            const res = await api.get(`/api/visualization/report/${reportId}/pdf`, { responseType: 'blob' });
            const url = URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
            const a = document.createElement('a');
            a.href = url;
            a.download = `report_${reportId}.pdf`;
            a.click();
            URL.revokeObjectURL(url);
            toast.success('PDF downloaded');
        } catch (err) {
            toast.error('PDF download failed');
        }
    };

    const exportData = async (fmt) => {
        try {
            const res = await api.get(`/api/core/export/${sheetId}/${fmt}`, { responseType: 'blob' });
            const ext = fmt === 'excel' ? 'xlsx' : fmt;
            const url = URL.createObjectURL(res.data);
            const a = document.createElement('a');
            a.href = url;
            a.download = `${sheetName.replace(/\s+/g, '_')}.${ext}`;
            a.click();
            URL.revokeObjectURL(url);
            toast.success(`Exported as ${fmt.toUpperCase()}`);
        } catch {
            toast.error('Export failed');
        }
    };

    const runForecast = async () => {
        if (!forecastCol.trim()) { toast.error('Enter a column name'); return; }
        try {
            const { data } = await api.post(`/api/core/forecast/${sheetId}`, { column_name: forecastCol, periods: forecastPeriods });
            setForecastResult(data.analysis || {});
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Forecast failed');
        }
    };

    if (loading) return <div className="page-loading"><div className="spinner" /></div>;

    return (
        <div className="page">
            <div className="page-header">
                <div>
                    <h1 className="page-title">Analytics</h1>
                    <p className="page-subtitle">AI-powered data analysis and reporting</p>
                </div>
                <select className="form-select" style={{ width: 'auto', minWidth: 200 }} value={sheetId} onChange={e => e.target.value && loadReport(e.target.value)}>
                    <option value="">Select a sheet...</option>
                    {sheets.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
            </div>

            {!report ? (
                <div className="empty-state card">
                    <h3>Select a sheet to generate analytics</h3>
                    <p>The AI will analyze your data and produce charts, metrics, and insights</p>
                </div>
            ) : (
                <>
                    {/* Executive Summary */}
                    <div className="report-summary card">
                        <div className="report-summary-badge">AI Analysis</div>
                        <h2 className="report-summary-title">{sheetName}</h2>
                        <p className="report-summary-text">{report.executive_summary || 'Analysis complete.'}</p>
                        <div className="report-summary-meta">
                            <span>{records.length} records analyzed</span>
                            <span>{(report.charts || []).length} charts</span>
                            <span>{(report.top_findings || []).length} findings</span>
                            <span>{(report.recommendations || []).length} recommendations</span>
                        </div>
                    </div>

                    {/* Key Metrics */}
                    {(report.key_metrics || []).length > 0 && (
                        <div className="metrics-row">
                            {report.key_metrics.map((m, i) => (
                                <div className="metric-card card" key={i}>
                                    <div className="metric-value">{m.value}</div>
                                    <div className="metric-label">{m.label}</div>
                                    {m.description && <div className="metric-desc">{m.description}</div>}
                                </div>
                            ))}
                        </div>
                    )}

                    {/* Tabs */}
                    <div className="report-tabs">
                        {['charts', 'findings', 'quality', 'recommendations', 'data'].map(t => (
                            <button key={t} className={`tab-btn${tab === t ? ' active' : ''}`} onClick={() => setTab(t)}>
                                {t === 'charts' ? 'Charts' : t === 'findings' ? 'Findings' : t === 'quality' ? 'Quality' : t === 'recommendations' ? 'Recommendations' : 'Raw Data'}
                            </button>
                        ))}
                    </div>

                    {/* Charts Tab */}
                    {tab === 'charts' && (
                        <div className="charts-grid">
                            {(report.charts || []).map((ch, i) => (
                                <ChartCard key={i} chart={ch} index={i} />
                            ))}
                            {!(report.charts || []).length && <p style={{ color: 'var(--text-muted)', padding: '1rem' }}>No charts available</p>}
                        </div>
                    )}

                    {/* Findings Tab */}
                    {tab === 'findings' && (
                        <div className="findings-list">
                            {(report.top_findings || []).map((f, i) => (
                                <div className="finding-card card" key={i}>
                                    <div className="finding-icon">{i + 1}</div>
                                    <div>
                                        <h4>{f.title}</h4>
                                        <p>{f.detail}</p>
                                    </div>
                                </div>
                            ))}
                            {!(report.top_findings || []).length && <p style={{ color: 'var(--text-muted)', padding: '1rem' }}>No findings</p>}
                        </div>
                    )}

                    {/* Quality Tab */}
                    {tab === 'quality' && (
                        <div className="card" style={{ padding: '1.5rem' }}>
                            <div style={{ textAlign: 'center', marginBottom: '1rem' }}>
                                <QualityRing value={report.data_quality?.completeness_pct || 0} />
                                <div style={{ marginTop: '0.4rem', color: 'var(--text-muted)', fontSize: '0.82rem' }}>Data Completeness</div>
                            </div>
                            {(report.data_quality?.issues || []).length > 0 && (
                                <div style={{ marginTop: '1rem' }}>
                                    <h4 style={{ fontSize: '0.88rem', marginBottom: '0.4rem' }}>Issues</h4>
                                    <ul style={{ paddingLeft: '1.2rem', fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                                        {report.data_quality.issues.map((s, i) => <li key={i} style={{ marginBottom: '0.2rem' }}>{s}</li>)}
                                    </ul>
                                </div>
                            )}
                            {(report.data_quality?.suggestions || []).length > 0 && (
                                <div style={{ marginTop: '0.75rem' }}>
                                    <h4 style={{ fontSize: '0.88rem', marginBottom: '0.4rem' }}>Suggestions</h4>
                                    <ul style={{ paddingLeft: '1.2rem', fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                                        {report.data_quality.suggestions.map((s, i) => <li key={i} style={{ marginBottom: '0.2rem' }}>{s}</li>)}
                                    </ul>
                                </div>
                            )}
                        </div>
                    )}

                    {/* Recommendations Tab */}
                    {tab === 'recommendations' && (
                        <div className="recs-list">
                            {(report.recommendations || []).map((r, i) => (
                                <div className={`rec-card card priority-${r.priority || 'medium'}`} key={i}>
                                    <span className="rec-priority">{(r.priority || 'MEDIUM').toUpperCase()}</span>
                                    <h4>{r.action}</h4>
                                    <p>{r.rationale || ''}</p>
                                </div>
                            ))}
                            {!(report.recommendations || []).length && <p style={{ color: 'var(--text-muted)', padding: '1rem' }}>No recommendations</p>}
                        </div>
                    )}

                    {/* Raw Data Tab */}
                    {tab === 'data' && (
                        <div className="card" style={{ padding: '1rem', overflowX: 'auto' }}>
                            {records.length > 0 ? (
                                <table className="data-table">
                                    <thead><tr>{Object.keys(records[0]).map(k => <th key={k}>{k}</th>)}</tr></thead>
                                    <tbody>{records.slice(0, 100).map((r, i) => (
                                        <tr key={i}>{Object.values(r).map((v, j) => <td key={j}>{String(v ?? '')}</td>)}</tr>
                                    ))}</tbody>
                                </table>
                            ) : <p style={{ color: 'var(--text-muted)' }}>No data</p>}
                        </div>
                    )}

                    {/* Custom Report */}
                    <div className="card" style={{ padding: '1.2rem', marginTop: '1rem' }}>
                        <h3 style={{ fontSize: '0.9rem', marginBottom: '0.3rem' }}>Custom Report</h3>
                        <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginBottom: '0.6rem' }}>Describe the specific analysis you need</p>
                        <textarea className="form-textarea" placeholder='e.g. "Compare placement rates across companies"' rows={2} value={customPrompt} onChange={e => setCustomPrompt(e.target.value)} />
                        <button className="btn btn-primary" style={{ marginTop: '0.5rem' }} onClick={generateCustom} disabled={customLoading || !customPrompt.trim()}>
                            {customLoading ? 'Generating...' : 'Generate Custom Report'}
                        </button>
                        {customReport && (
                            <div style={{ marginTop: '0.75rem' }}>
                                <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '0.5rem' }}>{customReport.executive_summary}</p>
                                {(customReport.charts || []).length > 0 && (
                                    <div className="charts-grid">{customReport.charts.map((ch, i) => <ChartCard key={i} chart={ch} index={i} prefix="custom" />)}</div>
                                )}
                                <div className="report-actions-row" style={{ marginTop: '0.5rem' }}>
                                    <button className="btn btn-sm btn-secondary" onClick={async () => {
                                        const id = await saveReport(customReport, `Custom: ${customPrompt.slice(0, 50)}`, 'custom');
                                        if (id) downloadPdf(id);
                                    }}>Save & Download PDF</button>
                                </div>
                            </div>
                        )}
                    </div>

                    {/* Actions */}
                    <div className="card" style={{ padding: '1.2rem', marginTop: '0.75rem' }}>
                        <h3 style={{ fontSize: '0.9rem', marginBottom: '0.5rem' }}>Actions</h3>
                        <div className="report-actions-row">
                            <button className="btn btn-primary btn-sm" onClick={async () => {
                                const id = await saveReport(report, `Full Report — ${sheetName}`);
                                if (id) toast.success('Saved');
                            }}>Save Report</button>
                            <button className="btn btn-secondary btn-sm" onClick={async () => {
                                const id = await saveReport(report, `Full Report — ${sheetName}`);
                                if (id) downloadPdf(id);
                            }}>Download PDF</button>
                        </div>
                        <h4 style={{ fontSize: '0.82rem', marginTop: '0.8rem', marginBottom: '0.3rem' }}>Export Data</h4>
                        <div className="report-actions-row">
                            <button className="btn btn-secondary btn-sm" onClick={() => exportData('csv')}>CSV</button>
                            <button className="btn btn-secondary btn-sm" onClick={() => exportData('json')}>JSON</button>
                            <button className="btn btn-secondary btn-sm" onClick={() => exportData('excel')}>Excel</button>
                        </div>
                        <h4 style={{ fontSize: '0.82rem', marginTop: '0.8rem', marginBottom: '0.3rem' }}>Forecast</h4>
                        <div style={{ display: 'flex', gap: '0.4rem' }}>
                            <input className="form-input" placeholder="Column name..." value={forecastCol} onChange={e => setForecastCol(e.target.value)} style={{ flex: 1 }} />
                            <input className="form-input" type="number" value={forecastPeriods} onChange={e => setForecastPeriods(parseInt(e.target.value) || 3)} min={1} max={12} style={{ width: 60 }} />
                            <button className="btn btn-secondary btn-sm" onClick={runForecast}>Forecast</button>
                        </div>
                        {forecastResult && (
                            <div className="card" style={{ padding: '0.8rem', marginTop: '0.5rem' }}>
                                <div style={{ fontWeight: 600, fontSize: '0.82rem', marginBottom: '0.3rem' }}>{forecastCol} Forecast ({forecastPeriods} periods)</div>
                                <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{forecastResult.summary || 'No summary'}</p>
                                <div style={{ marginTop: '0.3rem', fontSize: '0.78rem' }}>
                                    <span className={`status-badge ${forecastResult.trend === 'increasing' ? 'status-success' : forecastResult.trend === 'decreasing' ? 'status-error' : 'status-warning'}`}>
                                        {forecastResult.trend || 'unknown'}
                                    </span>
                                    {(forecastResult.forecasted_values || []).length > 0 && (
                                        <span style={{ marginLeft: '0.4rem' }}>Predicted: {forecastResult.forecasted_values.join(', ')}</span>
                                    )}
                                </div>
                            </div>
                        )}
                    </div>

                    {/* Report History */}
                    <div className="card" style={{ padding: '1.2rem', marginTop: '0.75rem' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                            <h3 style={{ fontSize: '0.9rem' }}>Previous Reports</h3>
                            <button className="btn btn-sm btn-ghost" onClick={() => loadHistory(sheetId)}>Refresh</button>
                        </div>
                        {history.length === 0 ? (
                            <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>No saved reports yet</p>
                        ) : (
                            history.map(r => (
                                <div className="history-item card" key={r.id}>
                                    <div className="history-item-header">
                                        <span className={`history-type-badge ${r.report_type}`}>{r.report_type === 'custom' ? 'Custom' : 'Full'}</span>
                                        <span className="history-date">{new Date(r.created_at).toLocaleString()}</span>
                                    </div>
                                    <div className="history-item-title">{r.title || 'Untitled'}</div>
                                    {r.requirement && <div className="history-item-req">"{r.requirement}"</div>}
                                    <div className="history-item-actions">
                                        <button className="btn btn-sm btn-ghost" onClick={() => downloadPdf(r.id)}>Download PDF</button>
                                    </div>
                                </div>
                            ))
                        )}
                    </div>
                </>
            )}
        </div>
    );
}

function ChartCard({ chart, index, prefix = 'report' }) {
    if (!chart || !chart.labels || !chart.data) return null;

    const type = chart.type === 'horizontalBar' ? 'bar' : (chart.type || 'bar');
    const data = {
        labels: chart.labels,
        datasets: [{ data: chart.data, backgroundColor: COLORS.slice(0, chart.labels.length), borderWidth: 0 }],
    };
    const opts = {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: chart.type === 'horizontalBar' ? 'y' : 'x',
        plugins: { legend: { display: type === 'doughnut' || type === 'pie' } },
    };

    const ChartComp = type === 'line' ? Line : type === 'doughnut' ? Doughnut : type === 'pie' ? Pie : Bar;

    return (
        <div className="chart-card card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.3rem' }}>
                <h3>{chart.title || `Chart ${index + 1}`}</h3>
                <span className="chart-type-badge">{chart.type || 'bar'}</span>
            </div>
            {chart.description && <p className="chart-desc">{chart.description}</p>}
            <div className="chart-canvas-wrap">
                <ChartComp data={data} options={opts} />
            </div>
            {chart.insight && <div className="chart-insight">{chart.insight}</div>}
        </div>
    );
}

function QualityRing({ value }) {
    return (
        <div className="quality-ring" style={{ margin: '0 auto' }}>
            <svg viewBox="0 0 36 36">
                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="2.5" />
                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeDasharray={`${value}, 100`} strokeLinecap="round" />
            </svg>
            <div className="quality-ring-value">{value}%</div>
        </div>
    );
}
