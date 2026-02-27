import { useState, useEffect, useRef } from 'react';
import api from '../api/client';
import toast from 'react-hot-toast';
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, LineElement, PointElement, ArcElement, Tooltip, Legend } from 'chart.js';
import { Bar, Line, Doughnut, Pie } from 'react-chartjs-2';

ChartJS.register(CategoryScale, LinearScale, BarElement, LineElement, PointElement, ArcElement, Tooltip, Legend);

const COLORS = ['rgba(99,102,241,0.85)', 'rgba(168,85,247,0.85)', 'rgba(236,72,153,0.85)', 'rgba(6,182,212,0.85)', 'rgba(16,185,129,0.85)', 'rgba(245,158,11,0.85)', 'rgba(239,68,68,0.85)', 'rgba(59,130,246,0.85)', 'rgba(34,197,94,0.85)', 'rgba(249,115,22,0.85)'];

export default function Chat() {
    const [sheets, setSheets] = useState([]);
    const [sheetId, setSheetId] = useState('');
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState('');
    const [sending, setSending] = useState(false);
    const messagesEnd = useRef(null);

    useEffect(() => {
        api.get('/api/sheets/').then((r) => setSheets(r.data)).catch(() => { });
    }, []);

    useEffect(() => {
        messagesEnd.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    const buildIndex = async () => {
        if (!sheetId) return;
        try {
            const { data } = await api.post(`/api/rag/build-index/${sheetId}`);
            toast.success(data.message);
            setMessages((m) => [...m, { type: 'system', text: `Index built: ${data.documents_indexed} documents indexed` }]);
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Failed to build index');
        }
    };

    const send = async (question = input.trim()) => {
        if (!question || !sheetId) return;
        const isChart = /chart|graph|plot|visualiz|pie|bar|line|doughnut/i.test(question);

        setMessages((m) => [...m, { type: 'user', text: question }]);
        setInput('');
        setSending(true);

        try {
            if (isChart) {
                const { data } = await api.post(`/api/core/nl-chart/${sheetId}`, { question });
                setMessages((m) => [...m, { type: 'assistant', text: data.answer || 'Here is your chart:', chart: data.chart }]);
            } else {
                const { data } = await api.post('/api/rag/chat', { sheet_id: parseInt(sheetId), question });
                setMessages((m) => [...m, { type: 'assistant', text: data.answer, sources: data.sources }]);
            }
        } catch (err) {
            setMessages((m) => [...m, { type: 'error', text: err.response?.data?.detail || err.message }]);
        } finally {
            setSending(false);
        }
    };

    const quickQuestions = [
        { q: 'Summarize all the data in this sheet', label: 'Summarize data' },
        { q: 'What are the most common values?', label: 'Common values' },
        { q: 'Are there any anomalies or unusual entries?', label: 'Find anomalies' },
        { q: 'How many records are there total?', label: 'Record count' },
    ];

    const chartPrompts = [
        { q: 'Show a bar chart of the top 5 values', label: 'Top 5 bar chart' },
        { q: 'Create a pie chart of the distribution', label: 'Distribution chart' },
        { q: 'Show a line chart of trends over time', label: 'Trend line' },
    ];

    return (
        <div className="page" style={{ padding: '0 2rem' }}>
            <div className="chat-layout">
                <div className="chat-sidebar card">
                    <h3 style={{ fontSize: '0.9rem', marginBottom: '0.75rem' }}>Chat</h3>
                    <div className="form-group">
                        <label className="form-label">Sheet</label>
                        <select className="form-select" value={sheetId} onChange={(e) => setSheetId(e.target.value)}>
                            <option value="">Select a sheet...</option>
                            {sheets.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                        </select>
                    </div>
                    <button className="btn btn-secondary btn-full" disabled={!sheetId} onClick={buildIndex}>Build Index</button>

                    <div className="quick-questions">
                        <h4>Quick Questions</h4>
                        {quickQuestions.map((q) => (
                            <button key={q.q} className="btn btn-sm btn-ghost" style={{ width: '100%', textAlign: 'left', justifyContent: 'flex-start' }}
                                onClick={() => send(q.q)} disabled={!sheetId}>{q.label}</button>
                        ))}
                        <h4 style={{ marginTop: '0.6rem' }}>Chart Prompts</h4>
                        {chartPrompts.map((q) => (
                            <button key={q.q} className="btn btn-sm btn-ghost" style={{ width: '100%', textAlign: 'left', justifyContent: 'flex-start' }}
                                onClick={() => send(q.q)} disabled={!sheetId}>{q.label}</button>
                        ))}
                    </div>
                </div>

                <div className="chat-main card">
                    <div className="chat-messages">
                        {messages.length === 0 && (
                            <div style={{ textAlign: 'center', padding: '3rem 1rem', color: 'var(--text-muted)' }}>
                                <h3 style={{ fontSize: '1rem', marginBottom: '0.3rem', color: 'var(--text-secondary)' }}>Ask questions about your data</h3>
                                <p style={{ fontSize: '0.82rem' }}>Select a sheet and build its index to start</p>
                            </div>
                        )}
                        {messages.map((msg, i) => (
                            <ChatMessage key={i} msg={msg} />
                        ))}
                        {sending && (
                            <div className="chat-msg">
                                <div className="typing-indicator"><span /><span /><span /></div>
                            </div>
                        )}
                        <div ref={messagesEnd} />
                    </div>
                    <div className="chat-input-area">
                        <input
                            placeholder="Ask a question..."
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            onKeyDown={(e) => e.key === 'Enter' && send()}
                            disabled={!sheetId || sending}
                        />
                        <button className="btn btn-primary" onClick={() => send()} disabled={!sheetId || sending || !input.trim()}>Send</button>
                    </div>
                </div>
            </div>
        </div>
    );
}

function ChatMessage({ msg }) {
    const labels = { user: 'You', assistant: 'AI', error: 'Error', system: 'System' };

    if (msg.type === 'system') {
        return <div className="chat-msg" style={{ textAlign: 'center', fontSize: '0.78rem', color: 'var(--text-muted)', padding: '0.4rem' }}>{msg.text}</div>;
    }

    return (
        <div className={`chat-msg chat-msg-${msg.type}`}>
            <div className="msg-bubble">
                <span className="msg-icon" style={{ fontWeight: 600, fontSize: '0.72rem', textTransform: 'uppercase', letterSpacing: '0.04em', color: msg.type === 'user' ? 'var(--accent)' : 'var(--text-muted)' }}>
                    {labels[msg.type] || ''}
                </span>
                <div className="msg-text">{msg.text}</div>
            </div>
            {msg.chart && <InlineChart chart={msg.chart} />}
            {msg.sources?.length > 0 && (
                <div className="msg-sources">
                    <h5>Sources:</h5>
                    <ul>{msg.sources.map((s, i) => <li key={i}>{s.text} <span style={{ opacity: 0.5 }}>({s.score})</span></li>)}</ul>
                </div>
            )}
        </div>
    );
}

function InlineChart({ chart }) {
    if (!chart || !chart.labels || !chart.data) return null;

    const type = chart.type === 'horizontalBar' ? 'bar' : (chart.type || 'bar');
    const data = {
        labels: chart.labels,
        datasets: [{
            data: chart.data,
            backgroundColor: COLORS.slice(0, chart.labels.length),
            borderWidth: 0,
        }],
    };
    const opts = {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: chart.type === 'horizontalBar' ? 'y' : 'x',
        plugins: { legend: { display: type === 'doughnut' || type === 'pie' } },
    };

    const ChartComp = type === 'line' ? Line : type === 'doughnut' ? Doughnut : type === 'pie' ? Pie : Bar;

    return (
        <div style={{ padding: '0.5rem 1rem', maxWidth: 400 }}>
            {chart.title && <div style={{ fontWeight: 600, fontSize: '0.82rem', marginBottom: '0.4rem' }}>{chart.title}</div>}
            <div style={{ height: 200 }}>
                <ChartComp data={data} options={opts} />
            </div>
            {chart.insight && <div className="chart-insight">{chart.insight}</div>}
        </div>
    );
}
