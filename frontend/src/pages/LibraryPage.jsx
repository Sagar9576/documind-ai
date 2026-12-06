import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileText,
  Search,
  Trash2,
  UploadCloud,
  MessageSquareText,
  Loader2,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';
import { documentsApi, extractErrorMessage } from '../services/api';
import { formatDate, formatFileSize } from '../utils/format';
import StatusBadge from '../components/StatusBadge';

export default function LibraryPage() {
  const [data, setData] = useState({ documents: [], total: 0, total_size_bytes: 0, total_chunks: 0 });
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState('');

  const loadDocuments = async () => {
    setError('');
    setLoading(true);
    try {
      const res = await documentsApi.list();
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not load your documents.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDocuments();
  }, []);

  const handleDelete = async (doc) => {
    if (!window.confirm(`Delete "${doc.original_filename}" and all of its vector embeddings?`)) {
      return;
    }
    setDeletingId(doc.id);
    setError('');
    try {
      await documentsApi.remove(doc.id);
      setData((prev) => {
        const remaining = prev.documents.filter((d) => d.id !== doc.id);
        return {
          documents: remaining,
          total: remaining.length,
          total_size_bytes: remaining.reduce((sum, d) => sum + d.file_size, 0),
          total_chunks: remaining.reduce((sum, d) => sum + d.chunk_count, 0),
        };
      });
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to delete document.'));
    } finally {
      setDeletingId(null);
    }
  };

  const filtered = data.documents.filter((d) =>
    d.original_filename.toLowerCase().includes(search.trim().toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Document Library</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            {data.total} PDFs • {data.total_chunks.toLocaleString()} indexed vector chunks •{' '}
            {formatFileSize(data.total_size_bytes)} total
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button onClick={loadDocuments} className="btn-secondary" title="Refresh">
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
          <Link to="/upload" className="btn-primary">
            <UploadCloud className="w-4 h-4" />
            Upload PDFs
          </Link>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 p-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 text-rose-700 dark:text-rose-300 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Search Bar */}
      <div className="relative max-w-md">
        <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search documents by filename..."
          className="input-field pl-10"
        />
      </div>

      {loading ? (
        <div className="card-surface p-12 flex items-center justify-center gap-2 text-slate-400">
          <Loader2 className="w-5 h-5 animate-spin text-brand-600" />
          <span className="text-sm">Loading document library...</span>
        </div>
      ) : filtered.length === 0 ? (
        <div className="card-surface p-12 text-center">
          <div className="w-12 h-12 mx-auto rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center mb-3">
            <FileText className="w-6 h-6" />
          </div>
          <p className="text-base font-semibold text-slate-900 dark:text-white">
            {search ? 'No matching PDFs found' : 'Your document library is empty'}
          </p>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            {search
              ? 'Try another search query.'
              : 'Upload PDF files to index them into your private vector database.'}
          </p>
          {!search && (
            <Link to="/upload" className="btn-primary mt-5">
              <UploadCloud className="w-4 h-4" />
              Upload First PDF
            </Link>
          )}
        </div>
      ) : (
        <div className="card-surface overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/40 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  <th className="py-3.5 px-5">Document</th>
                  <th className="py-3.5 px-4">Size</th>
                  <th className="py-3.5 px-4">Pages / Chunks</th>
                  <th className="py-3.5 px-4">Uploaded</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
                {filtered.map((doc) => (
                  <tr
                    key={doc.id}
                    className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition"
                  >
                    <td className="py-4 px-5">
                      <div className="flex items-center gap-3 min-w-[200px]">
                        <div className="p-2 rounded-xl bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-400 shrink-0">
                          <FileText className="w-4 h-4" />
                        </div>
                        <div className="min-w-0">
                          <p className="font-medium text-slate-900 dark:text-slate-100 truncate max-w-xs">
                            {doc.original_filename}
                          </p>
                          {doc.error_message && (
                            <p className="text-xs text-rose-500 truncate max-w-xs">
                              {doc.error_message}
                            </p>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="py-4 px-4 text-slate-600 dark:text-slate-300 whitespace-nowrap">
                      {formatFileSize(doc.file_size)}
                    </td>
                    <td className="py-4 px-4 text-slate-600 dark:text-slate-300 whitespace-nowrap">
                      {doc.page_count} pg • {doc.chunk_count} chunks
                    </td>
                    <td className="py-4 px-4 text-slate-500 dark:text-slate-400 whitespace-nowrap">
                      {formatDate(doc.created_at)}
                    </td>
                    <td className="py-4 px-4 whitespace-nowrap">
                      <StatusBadge status={doc.status} />
                    </td>
                    <td className="py-4 px-5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-2">
                        <Link
                          to={`/chat?doc=${doc.id}`}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-brand-700 dark:text-brand-300 bg-brand-50 dark:bg-brand-500/15 hover:bg-brand-100 dark:hover:bg-brand-500/25 transition"
                        >
                          <MessageSquareText className="w-3.5 h-3.5" />
                          Ask AI
                        </Link>
                        <button
                          onClick={() => handleDelete(doc)}
                          disabled={deletingId === doc.id}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-500/15 transition disabled:opacity-50"
                          title="Delete document"
                        >
                          {deletingId === doc.id ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                          ) : (
                            <Trash2 className="w-4 h-4" />
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
