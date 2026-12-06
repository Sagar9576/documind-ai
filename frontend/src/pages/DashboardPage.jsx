import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileText,
  Layers,
  HardDrive,
  Cpu,
  UploadCloud,
  MessageSquareText,
  ArrowRight,
  AlertTriangle,
  Loader2,
  Clock,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { chatApi, documentsApi, systemApi } from '../services/api';
import { formatDate, formatDateTime, formatFileSize } from '../utils/format';
import StatusBadge from '../components/StatusBadge';

export default function DashboardPage() {
  const { user } = useAuth();
  const [docData, setDocData] = useState({ documents: [], total: 0, total_size_bytes: 0, total_chunks: 0 });
  const [sessions, setSessions] = useState([]);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadDashboard() {
      try {
        const [docsRes, histRes, healthRes] = await Promise.all([
          documentsApi.list(),
          chatApi.history(),
          systemApi.health(),
        ]);
        if (!active) return;
        setDocData(docsRes);
        setSessions(histRes.sessions || []);
        setHealth(healthRes);
      } catch {
        // Handled gracefully with empty states
      } finally {
        if (active) setLoading(false);
      }
    }
    loadDashboard();
    return () => {
      active = false;
    };
  }, []);

  const stats = [
    {
      label: 'Indexed PDFs',
      value: docData.total,
      sub: 'Isolated to your account',
      icon: FileText,
      color: 'text-brand-600 dark:text-brand-400 bg-brand-50 dark:bg-brand-500/15',
    },
    {
      label: 'Vector Chunks',
      value: docData.total_chunks.toLocaleString(),
      sub: 'FAISS cosine index',
      icon: Layers,
      color: 'text-violet-600 dark:text-violet-400 bg-violet-50 dark:bg-violet-500/15',
    },
    {
      label: 'Storage Used',
      value: formatFileSize(docData.total_size_bytes),
      sub: `Max ${health?.max_file_size_mb || 25} MB / file`,
      icon: HardDrive,
      color: 'text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-500/15',
    },
    {
      label: 'LLM Provider',
      value: health ? health.llm_provider.toUpperCase() : '—',
      sub: health?.is_mock_mode ? 'Mock Dev Mode Active' : health?.llm_model || 'Connecting...',
      icon: Cpu,
      color: health?.is_mock_mode
        ? 'text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-500/15'
        : 'text-sky-600 dark:text-sky-400 bg-sky-50 dark:bg-sky-500/15',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Welcome back, {user?.full_name?.split(' ')[0]}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Monitor your indexed PDF knowledge base and start citation-backed AI conversations.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link to="/upload" className="btn-secondary">
            <UploadCloud className="w-4 h-4" />
            Upload PDF
          </Link>
          <Link to="/chat" className="btn-primary">
            <MessageSquareText className="w-4 h-4" />
            Ask DocuMind AI
          </Link>
        </div>
      </div>

      {/* Transparent Mock Mode Notice */}
      {health?.is_mock_mode && (
        <div className="flex items-start gap-3 p-4 rounded-2xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30 text-amber-900 dark:text-amber-200 text-sm">
          <AlertTriangle className="w-5 h-5 shrink-0 text-amber-600 dark:text-amber-400 mt-0.5" />
          <div>
            <p className="font-semibold">Running in Development Mock Mode (No LLM API Key Detected)</p>
            <p className="mt-0.5 text-xs sm:text-sm opacity-90">
              Real PDF extraction, Sentence-Transformers embeddings, and FAISS retrieval are fully active.
              To enable live natural-language LLM answers, configure <code className="font-mono font-semibold">GROQ_API_KEY</code>,{' '}
              <code className="font-mono font-semibold">OPENAI_API_KEY</code>, or{' '}
              <code className="font-mono font-semibold">HUGGINGFACE_API_KEY</code> in <code className="font-mono">backend/.env</code> and restart the server.
            </p>
          </div>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map(({ label, value, sub, icon: Icon, color }) => (
          <div key={label} className="card-surface p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</p>
              <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1.5">
                {loading ? '—' : value}
              </p>
              <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">{sub}</p>
            </div>
            <div className={`p-2.5 rounded-xl ${color}`}>
              <Icon className="w-5 h-5" />
            </div>
          </div>
        ))}
      </div>

      {loading ? (
        <div className="card-surface p-12 flex items-center justify-center text-slate-400 gap-2">
          <Loader2 className="w-5 h-5 animate-spin text-brand-600" />
          <span className="text-sm">Loading workspace data...</span>
        </div>
      ) : (
        <div className="grid lg:grid-cols-2 gap-6">
          {/* Recent Documents */}
          <div className="card-surface p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-semibold text-base text-slate-900 dark:text-white">
                Recent Documents
              </h2>
              <Link
                to="/library"
                className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline inline-flex items-center gap-1"
              >
                View all <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {docData.documents.length === 0 ? (
              <div className="py-10 text-center">
                <p className="text-sm text-slate-500 dark:text-slate-400">
                  No PDFs uploaded yet. Upload your first document to begin.
                </p>
                <Link to="/upload" className="btn-primary mt-4">
                  <UploadCloud className="w-4 h-4" />
                  Upload PDF
                </Link>
              </div>
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-slate-800">
                {docData.documents.slice(0, 5).map((doc) => (
                  <div key={doc.id} className="py-3 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="p-2 rounded-lg bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-400">
                        <FileText className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-slate-900 dark:text-slate-100 truncate">
                          {doc.original_filename}
                        </p>
                        <p className="text-xs text-slate-500 dark:text-slate-400">
                          {formatFileSize(doc.file_size)} • {doc.page_count} pages • {doc.chunk_count} chunks • {formatDate(doc.created_at)}
                        </p>
                      </div>
                    </div>
                    <StatusBadge status={doc.status} />
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Recent Conversations */}
          <div className="card-surface p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-semibold text-base text-slate-900 dark:text-white">
                Recent Conversations
              </h2>
              <Link
                to="/history"
                className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline inline-flex items-center gap-1"
              >
                View history <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {sessions.length === 0 ? (
              <div className="py-10 text-center">
                <p className="text-sm text-slate-500 dark:text-slate-400">
                  No conversations yet. Ask a question about your uploaded PDFs.
                </p>
                <Link to="/chat" className="btn-secondary mt-4">
                  <MessageSquareText className="w-4 h-4" />
                  Start a Chat
                </Link>
              </div>
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-slate-800">
                {sessions.slice(0, 5).map((s) => (
                  <Link
                    key={s.id}
                    to={`/chat?session=${s.id}`}
                    className="block py-3 hover:bg-slate-50 dark:hover:bg-slate-800/40 -mx-2 px-2 rounded-xl transition"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium text-slate-900 dark:text-slate-100 truncate">
                        {s.title}
                      </p>
                      <span className="text-[11px] text-slate-400 shrink-0 inline-flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {formatDateTime(s.updated_at)}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400 truncate mt-1">
                      {s.last_message_preview || `${s.message_count} messages`}
                    </p>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
