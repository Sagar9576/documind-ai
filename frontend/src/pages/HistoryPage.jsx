import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  History,
  MessageSquareText,
  Trash2,
  Search,
  Clock,
  ArrowRight,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import { chatApi, extractErrorMessage } from '../services/api';
import { formatDateTime } from '../utils/format';

export default function HistoryPage() {
  const [sessions, setSessions] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    async function load() {
      try {
        const res = await chatApi.history();
        setSessions(res.sessions || []);
      } catch (err) {
        setError(extractErrorMessage(err, 'Failed to load chat history.'));
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const handleDelete = async (session) => {
    if (!window.confirm(`Delete conversation "${session.title}"?`)) return;
    setDeletingId(session.id);
    setError('');
    try {
      await chatApi.deleteSession(session.id);
      setSessions((prev) => prev.filter((s) => s.id !== session.id));
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to delete session.'));
    } finally {
      setDeletingId(null);
    }
  };

  const filtered = sessions.filter(
    (s) =>
      s.title.toLowerCase().includes(search.toLowerCase()) ||
      (s.last_message_preview || '').toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Chat History</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Resume any previous AI conversation with full message transcripts and saved citations.
          </p>
        </div>
        <Link to="/chat" className="btn-primary">
          <MessageSquareText className="w-4 h-4" />
          New Conversation
        </Link>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 text-rose-700 dark:text-rose-300 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="relative max-w-md">
        <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search conversations..."
          className="input-field pl-10"
        />
      </div>

      {loading ? (
        <div className="card-surface p-12 flex items-center justify-center gap-2 text-slate-400">
          <Loader2 className="w-5 h-5 animate-spin text-brand-600" />
          <span className="text-sm">Loading conversations...</span>
        </div>
      ) : filtered.length === 0 ? (
        <div className="card-surface p-12 text-center">
          <div className="w-12 h-12 mx-auto rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center mb-3">
            <History className="w-6 h-6" />
          </div>
          <p className="text-base font-semibold text-slate-900 dark:text-white">
            {search ? 'No matching conversations' : 'No chat history yet'}
          </p>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Ask your first question in the AI Chat interface to create a conversation thread.
          </p>
          <Link to="/chat" className="btn-primary mt-5">
            Open AI Chat
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((s) => (
            <div
              key={s.id}
              className="card-surface p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:border-brand-300 dark:hover:border-brand-500/40 transition"
            >
              <div className="min-w-0">
                <Link
                  to={`/chat?session=${s.id}`}
                  className="text-base font-semibold text-slate-900 dark:text-white hover:text-brand-600 dark:hover:text-brand-400 transition block truncate"
                >
                  {s.title}
                </Link>
                <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1 line-clamp-2">
                  {s.last_message_preview || 'No preview available'}
                </p>
                <div className="flex items-center gap-3 mt-2.5 text-xs text-slate-400">
                  <span className="inline-flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5" />
                    Updated {formatDateTime(s.updated_at)}
                  </span>
                  <span>•</span>
                  <span>{s.message_count} messages</span>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <Link to={`/chat?session=${s.id}`} className="btn-secondary py-2 px-3.5 text-xs">
                  Resume
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
                <button
                  onClick={() => handleDelete(s)}
                  disabled={deletingId === s.id}
                  className="p-2 rounded-xl text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-500/15 transition"
                  title="Delete conversation"
                >
                  {deletingId === s.id ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Trash2 className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
