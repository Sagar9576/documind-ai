import React, { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Send,
  Plus,
  FileText,
  Sparkles,
  ChevronDown,
  ChevronUp,
  Loader2,
  AlertCircle,
  BookOpen,
  Filter,
  Check,
  MessageSquare,
  UploadCloud,
} from 'lucide-react';
import { chatApi, documentsApi, extractErrorMessage } from '../services/api';
import CitationModal from '../components/CitationModal';

function renderFormattedText(text) {
  if (!text) return null;
  // Clean lightweight rendering for paragraphs, bold (**text**), and quote lines (> ...)
  return text.split('\n').map((line, i) => {
    const trimmed = line.trim();
    if (!trimmed) return <div key={i} className="h-2" />;

    const isQuote = trimmed.startsWith('>');
    const cleanLine = isQuote ? trimmed.slice(1).trim() : trimmed;

    const parts = cleanLine.split(/(\*\*.*?\*\*)/g).map((part, idx) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return (
          <strong key={idx} className="font-semibold text-slate-900 dark:text-white">
            {part.slice(2, -2)}
          </strong>
        );
      }
      return <React.Fragment key={idx}>{part}</React.Fragment>;
    });

    if (isQuote) {
      return (
        <blockquote
          key={i}
          className="pl-3 py-1 my-1 border-l-2 border-brand-400 text-slate-600 dark:text-slate-300 bg-slate-100/70 dark:bg-slate-800/60 rounded-r-lg text-xs leading-relaxed"
        >
          {parts}
        </blockquote>
      );
    }

    return (
      <p key={i} className="leading-relaxed">
        {parts}
      </p>
    );
  });
}

export default function ChatPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialSessionId = searchParams.get('session');
  const initialDocId = searchParams.get('doc');

  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState(initialDocId ? [initialDocId] : []);
  const [showDocFilter, setShowDocFilter] = useState(Boolean(initialDocId));

  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(initialSessionId || null);
  const [messages, setMessages] = useState([]);

  const [question, setQuestion] = useState('');
  const [loadingInit, setLoadingInit] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');

  const [expandedPassages, setExpandedPassages] = useState({});
  const [activeCitation, setActiveCitation] = useState(null);

  const bottomRef = useRef(null);

  useEffect(() => {
    let mounted = true;
    async function bootstrap() {
      try {
        const [docsRes, histRes] = await Promise.all([
          documentsApi.list(),
          chatApi.history(initialSessionId || undefined),
        ]);
        if (!mounted) return;
        setDocuments(docsRes.documents || []);
        setSessions(histRes.sessions || []);
        if (initialSessionId && histRes.active_session_id) {
          setActiveSessionId(histRes.active_session_id);
          setMessages(histRes.messages || []);
        }
      } catch (err) {
        if (mounted) setError(extractErrorMessage(err, 'Failed to initialize AI chat.'));
      } finally {
        if (mounted) setLoadingInit(false);
      }
    }
    bootstrap();
    return () => {
      mounted = false;
    };
  }, [initialSessionId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const loadSession = async (sessionId) => {
    setError('');
    setActiveSessionId(sessionId);
    setSearchParams(sessionId ? { session: sessionId } : {});
    try {
      const res = await chatApi.history(sessionId);
      setSessions(res.sessions || []);
      setMessages(res.messages || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not load conversation.'));
    }
  };

  const startNewChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setError('');
    setSearchParams({});
  };

  const toggleDocScope = (docId) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  };

  const handleSend = async (e) => {
    e?.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || sending) return;

    setError('');
    setQuestion('');
    setSending(true);

    const optimisticUserMsg = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: trimmed,
      citations: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      const payload = {
        question: trimmed,
        session_id: activeSessionId || undefined,
        document_ids: selectedDocIds.length > 0 ? selectedDocIds : undefined,
      };
      const res = await chatApi.ask(payload);

      const assistantMsg = {
        id: res.message_id,
        role: 'assistant',
        content: res.answer,
        citations: res.citations || [],
        provider_used: res.provider_used,
        model_used: res.model_used,
        is_mock_mode: res.is_mock_mode,
        grounded: res.grounded,
        created_at: res.created_at,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setActiveSessionId(res.session_id);

      // Refresh session sidebar
      const hist = await chatApi.history(res.session_id);
      setSessions(hist.sessions || []);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to get an answer from DocuMind AI.'));
      // Remove optimistic message on hard failure
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUserMsg.id));
    } finally {
      setSending(false);
    }
  };

  const samplePrompts = [
    'What is the paid time off and parental leave policy?',
    'What uptime SLA percentage and service credits are guaranteed?',
    'Summarize the key grading breakdown and project deadlines.',
  ];

  return (
    <div className="h-[calc(100vh-8.5rem)] lg:h-[calc(100vh-4rem)] flex flex-col lg:flex-row gap-4">
      {/* Left Conversation Sidebar */}
      <div className="lg:w-64 shrink-0 card-surface flex flex-col overflow-hidden max-h-48 lg:max-h-full">
        <div className="p-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Conversations
          </span>
          <button
            onClick={startNewChat}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold bg-brand-600 text-white hover:bg-brand-700 transition"
          >
            <Plus className="w-3.5 h-3.5" />
            New
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {sessions.length === 0 ? (
            <p className="text-xs text-slate-400 text-center py-6 px-2">
              Your conversations will appear here.
            </p>
          ) : (
            sessions.map((s) => (
              <button
                key={s.id}
                onClick={() => loadSession(s.id)}
                className={`w-full text-left px-3 py-2 rounded-xl text-xs transition flex items-start gap-2 ${
                  activeSessionId === s.id
                    ? 'bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300 font-semibold'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                <MessageSquare className="w-3.5 h-3.5 shrink-0 mt-0.5 opacity-70" />
                <span className="truncate">{s.title}</span>
              </button>
            ))
          )}
        </div>
      </div>

      {/* Main Chat Panel */}
      <div className="flex-1 card-surface flex flex-col overflow-hidden min-h-0">
        {/* Chat Header + Document Scope Bar */}
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-400 flex items-center justify-center">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <h1 className="text-sm font-bold text-slate-900 dark:text-white">
                DocuMind AI Assistant
              </h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                {selectedDocIds.length > 0
                  ? `Scoped to ${selectedDocIds.length} selected PDF(s)`
                  : `Searching across all ${documents.length} indexed PDF(s)`}
              </p>
            </div>
          </div>

          <button
            onClick={() => setShowDocFilter((v) => !v)}
            className={`btn-secondary py-1.5 px-3 text-xs ${
              selectedDocIds.length > 0 ? 'border-brand-400 text-brand-700 dark:text-brand-300' : ''
            }`}
          >
            <Filter className="w-3.5 h-3.5" />
            Filter PDFs ({selectedDocIds.length || 'All'})
          </button>
        </div>

        {/* Collapsible Document Filter Bar */}
        {showDocFilter && (
          <div className="px-5 py-3 bg-slate-50 dark:bg-slate-950/60 border-b border-slate-200 dark:border-slate-800">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
                Select specific PDFs to search (leave unselected to search all):
              </span>
              {selectedDocIds.length > 0 && (
                <button
                  onClick={() => setSelectedDocIds([])}
                  className="text-xs text-brand-600 dark:text-brand-400 hover:underline"
                >
                  Clear filter
                </button>
              )}
            </div>
            {documents.length === 0 ? (
              <p className="text-xs text-slate-400">
                No documents indexed yet.{' '}
                <Link to="/upload" className="text-brand-600 underline">
                  Upload PDFs
                </Link>
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {documents.map((doc) => {
                  const selected = selectedDocIds.includes(doc.id);
                  return (
                    <button
                      key={doc.id}
                      onClick={() => toggleDocScope(doc.id)}
                      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium border transition ${
                        selected
                          ? 'bg-brand-600 text-white border-brand-600'
                          : 'bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-brand-400'
                      }`}
                    >
                      {selected ? <Check className="w-3 h-3" /> : <FileText className="w-3 h-3" />}
                      <span className="max-w-[180px] truncate">{doc.original_filename}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Messages Scroll Area */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loadingInit ? (
            <div className="h-full flex items-center justify-center text-slate-400 gap-2">
              <Loader2 className="w-5 h-5 animate-spin text-brand-600" />
              <span className="text-sm">Loading chat workspace...</span>
            </div>
          ) : messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto py-8">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-brand-500/15 to-violet-500/15 text-brand-600 dark:text-brand-400 flex items-center justify-center mb-4">
                <BookOpen className="w-7 h-7" />
              </div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                Ask anything about your PDFs
              </h2>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1.5">
                Every answer is grounded strictly in your uploaded documents with clickable page
                citations and retrieved passages.
              </p>

              {documents.length === 0 ? (
                <Link to="/upload" className="btn-primary mt-5">
                  <UploadCloud className="w-4 h-4" />
                  Upload Your First PDF
                </Link>
              ) : (
                <div className="mt-6 w-full space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Try asking
                  </p>
                  {samplePrompts.map((prompt) => (
                    <button
                      key={prompt}
                      onClick={() => setQuestion(prompt)}
                      className="w-full text-left px-4 py-2.5 rounded-xl text-xs sm:text-sm text-slate-700 dark:text-slate-200 bg-slate-50 dark:bg-slate-800/60 hover:bg-brand-50 dark:hover:bg-brand-500/15 border border-slate-200/80 dark:border-slate-700/80 transition"
                    >
                      “{prompt}”
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === 'user';
              const isExpanded = Boolean(expandedPassages[msg.id]);

              return (
                <div
                  key={msg.id}
                  className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[90%] sm:max-w-[82%] rounded-2xl px-4 py-3.5 text-sm ${
                      isUser
                        ? 'bg-brand-600 text-white rounded-br-md shadow-sm'
                        : 'bg-slate-50 dark:bg-slate-800/70 border border-slate-200/80 dark:border-slate-700/80 text-slate-800 dark:text-slate-100 rounded-bl-md'
                    }`}
                  >
                    {isUser ? (
                      <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                    ) : (
                      <div className="space-y-3">
                        {/* Provider / Mock Mode Metadata Badge */}
                        <div className="flex flex-wrap items-center gap-2 text-[11px]">
                          <span
                            className={`px-2 py-0.5 rounded-full font-semibold ${
                              msg.is_mock_mode
                                ? 'bg-amber-100 text-amber-800 dark:bg-amber-500/20 dark:text-amber-300'
                                : 'bg-brand-100 text-brand-700 dark:bg-brand-500/20 dark:text-brand-300'
                            }`}
                          >
                            {msg.is_mock_mode
                              ? 'Mock Dev Mode (Real FAISS Retrieval)'
                              : `${msg.provider_used || 'AI'} • ${msg.model_used || ''}`}
                          </span>
                          {msg.citations?.length > 0 && (
                            <span className="text-slate-400">
                              {msg.citations.length} source passage{msg.citations.length > 1 ? 's' : ''}
                            </span>
                          )}
                        </div>

                        {/* Formatted Answer Body */}
                        <div className="space-y-1 text-sm">{renderFormattedText(msg.content)}</div>

                        {/* Interactive Source Citation Pills */}
                        {msg.citations && msg.citations.length > 0 && (
                          <div className="pt-2.5 border-t border-slate-200/80 dark:border-slate-700/80 space-y-2.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              {msg.citations.map((cit, idx) => (
                                <button
                                  key={`${cit.chunk_id}-${idx}`}
                                  onClick={() => setActiveCitation(cit)}
                                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-brand-700 dark:text-brand-300 hover:border-brand-400 hover:bg-brand-50/50 dark:hover:bg-brand-500/10 transition"
                                >
                                  <FileText className="w-3 h-3 shrink-0" />
                                  <span className="max-w-[150px] truncate">{cit.filename}</span>
                                  <span className="text-slate-400">p.{cit.page_number}</span>
                                  <span className="text-[10px] font-semibold text-emerald-600 dark:text-emerald-400">
                                    {Math.round(cit.similarity_score * 100)}%
                                  </span>
                                </button>
                              ))}
                            </div>

                            {/* Expandable Retrieved Passages */}
                            <button
                              onClick={() =>
                                setExpandedPassages((prev) => ({
                                  ...prev,
                                  [msg.id]: !prev[msg.id],
                                }))
                              }
                              className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-brand-600 dark:hover:text-brand-400 transition"
                            >
                              {isExpanded ? (
                                <>
                                  <ChevronUp className="w-3.5 h-3.5" />
                                  Hide retrieved passages
                                </>
                              ) : (
                                <>
                                  <ChevronDown className="w-3.5 h-3.5" />
                                  Inspect retrieved passages ({msg.citations.length})
                                </>
                              )}
                            </button>

                            {isExpanded && (
                              <div className="space-y-2 pt-1">
                                {msg.citations.map((cit, idx) => (
                                  <div
                                    key={`exp-${cit.chunk_id}-${idx}`}
                                    onClick={() => setActiveCitation(cit)}
                                    className="p-3 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 cursor-pointer hover:border-brand-400 transition"
                                  >
                                    <div className="flex items-center justify-between text-[11px] font-semibold text-slate-500 dark:text-slate-400 mb-1">
                                      <span>
                                        {cit.filename} — Page {cit.page_number}
                                      </span>
                                      <span className="text-emerald-600 dark:text-emerald-400">
                                        Score: {cit.similarity_score.toFixed(3)}
                                      </span>
                                    </div>
                                    <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-3 leading-relaxed">
                                      {cit.excerpt}
                                    </p>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })
          )}

          {sending && (
            <div className="flex justify-start">
              <div className="px-4 py-3 rounded-2xl rounded-bl-md bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 flex items-center gap-2.5 text-sm text-slate-500">
                <Loader2 className="w-4 h-4 animate-spin text-brand-600" />
                <span>Searching vector index & synthesizing grounded answer...</span>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Error Banner */}
        {error && (
          <div className="mx-5 mb-2 flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 text-rose-700 dark:text-rose-300 text-xs">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Composer Input */}
        <form
          onSubmit={handleSend}
          className="p-4 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-end gap-2.5"
        >
          <textarea
            rows={1}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder="Ask a question about your uploaded PDFs (Enter to send, Shift+Enter for new line)..."
            className="input-field resize-none min-h-[44px] max-h-32 py-2.5"
            disabled={sending}
          />
          <button
            type="submit"
            disabled={sending || !question.trim()}
            className="btn-primary h-[44px] px-4 shrink-0"
          >
            {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            <span className="hidden sm:inline">Ask</span>
          </button>
        </form>
      </div>

      {/* Full Passage Modal */}
      <CitationModal citation={activeCitation} onClose={() => setActiveCitation(null)} />
    </div>
  );
}
