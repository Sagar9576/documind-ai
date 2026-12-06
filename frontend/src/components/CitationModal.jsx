import React from 'react';
import { X, FileText, Hash, Sparkles } from 'lucide-react';

export default function CitationModal({ citation, onClose }) {
  if (!citation) return null;

  const pct = Math.round((citation.similarity_score || 0) * 100);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 px-6 py-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2.5 rounded-xl bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-400">
              <FileText className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100 truncate">
                {citation.filename}
              </h3>
              <div className="flex flex-wrap items-center gap-2 mt-1 text-xs text-slate-500 dark:text-slate-400">
                <span className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 font-medium">
                  Page {citation.page_number}
                </span>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 font-medium">
                  <Sparkles className="w-3 h-3" />
                  {pct}% semantic match
                </span>
                <span className="inline-flex items-center gap-1 font-mono text-[11px]">
                  <Hash className="w-3 h-3" />
                  {citation.chunk_id}
                </span>
              </div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            aria-label="Close citation preview"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 max-h-[65vh] overflow-y-auto">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
            Retrieved Passage Context
          </p>
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200/80 dark:border-slate-800 text-sm leading-relaxed text-slate-700 dark:text-slate-200 whitespace-pre-wrap">
            {citation.excerpt}
          </div>
        </div>

        <div className="flex items-center justify-between px-6 py-3.5 bg-slate-50/70 dark:bg-slate-950/60 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500">
          <span>Document ID: {citation.document_id}</span>
          <button onClick={onClose} className="btn-secondary py-1.5 px-3 text-xs">
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
