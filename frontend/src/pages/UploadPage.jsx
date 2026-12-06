import React, { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  X,
  CheckCircle2,
  AlertCircle,
  Loader2,
  MessageSquareText,
  Sparkles,
} from 'lucide-react';
import { documentsApi, extractErrorMessage } from '../services/api';
import { formatFileSize } from '../utils/format';

const MAX_SIZE_BYTES = 25 * 1024 * 1024;

export default function UploadPage() {
  const inputRef = useRef(null);
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const [results, setResults] = useState([]);

  const addFiles = (incoming) => {
    setError('');
    const valid = [];
    const errors = [];

    Array.from(incoming).forEach((file) => {
      if (!file.name.toLowerCase().endsWith('.pdf')) {
        errors.push(`${file.name}: Only .pdf files are supported.`);
      } else if (file.size === 0) {
        errors.push(`${file.name}: File is empty.`);
      } else if (file.size > MAX_SIZE_BYTES) {
        errors.push(`${file.name}: Exceeds 25 MB limit.`);
      } else {
        valid.push(file);
      }
    });

    if (errors.length) {
      setError(errors.join(' '));
    }
    if (valid.length) {
      setSelectedFiles((prev) => {
        const names = new Set(prev.map((f) => `${f.name}-${f.size}`));
        const deduped = valid.filter((f) => !names.has(`${f.name}-${f.size}`));
        return [...prev, ...deduped];
      });
    }
  };

  const removeQueued = (idx) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer?.files?.length) {
      addFiles(e.dataTransfer.files);
    }
  };

  const handleUpload = async () => {
    if (!selectedFiles.length) return;
    setError('');
    setUploading(true);
    setProgress(10);
    try {
      const res = await documentsApi.upload(selectedFiles, (pct) => {
        // Reserve 75-100% visually for server-side PDF extraction & FAISS embedding
        setProgress(Math.min(75, Math.max(15, Math.round(pct * 0.75))));
      });
      setProgress(100);
      setResults((prev) => [...res.uploaded, ...prev]);
      setSelectedFiles([]);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to upload and index PDFs.'));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Upload PDF Documents</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Upload one or multiple PDFs. DocuMind extracts text with PyMuPDF, chunks by page metadata,
          generates Sentence-Transformer embeddings, and indexes them into your private FAISS store.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 p-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 text-rose-700 dark:text-rose-300 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`card-surface p-10 sm:p-14 border-2 border-dashed cursor-pointer transition-all text-center ${
          dragging
            ? 'border-brand-500 bg-brand-50/50 dark:bg-brand-500/10'
            : 'border-slate-300 dark:border-slate-700 hover:border-brand-400 dark:hover:border-brand-500/60'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,application/pdf"
          multiple
          className="hidden"
          onChange={(e) => {
            if (e.target.files?.length) addFiles(e.target.files);
            e.target.value = '';
          }}
        />
        <div className="w-14 h-14 mx-auto rounded-2xl bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-400 flex items-center justify-center mb-4">
          <UploadCloud className="w-7 h-7" />
        </div>
        <p className="text-base font-semibold text-slate-900 dark:text-white">
          Drop your PDF files here, or click to browse
        </p>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1.5">
          Supports multiple PDFs at once • Up to 25 MB per file • Strict PDF header validation
        </p>
      </div>

      {/* Queued Files */}
      {selectedFiles.length > 0 && (
        <div className="card-surface p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Ready to Index ({selectedFiles.length} {selectedFiles.length === 1 ? 'file' : 'files'})
            </h2>
            <button
              onClick={() => setSelectedFiles([])}
              disabled={uploading}
              className="text-xs text-slate-500 hover:text-rose-600 transition"
            >
              Clear all
            </button>
          </div>

          <div className="space-y-2">
            {selectedFiles.map((file, idx) => (
              <div
                key={`${file.name}-${idx}`}
                className="flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-700/70"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <FileText className="w-4.5 h-4.5 text-brand-600 shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-100 truncate">
                      {file.name}
                    </p>
                    <p className="text-xs text-slate-500">{formatFileSize(file.size)}</p>
                  </div>
                </div>
                <button
                  onClick={() => removeQueued(idx)}
                  disabled={uploading}
                  className="p-1 text-slate-400 hover:text-rose-600 transition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>

          {uploading && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5 text-brand-500 animate-pulse" />
                  Extracting text, generating embeddings & updating FAISS index...
                </span>
                <span>{progress}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-brand-500 to-violet-500 transition-all duration-300"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

          <div className="flex justify-end">
            <button onClick={handleUpload} disabled={uploading} className="btn-primary">
              {uploading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Indexing Documents...
                </>
              ) : (
                <>
                  <UploadCloud className="w-4 h-4" />
                  Upload & Index {selectedFiles.length} PDF{selectedFiles.length > 1 ? 's' : ''}
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* Completed Results */}
      {results.length > 0 && (
        <div className="card-surface p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-semibold text-sm">
              <CheckCircle2 className="w-5 h-5" />
              Successfully Indexed ({results.length})
            </div>
            <Link to="/chat" className="btn-primary py-2 text-xs">
              <MessageSquareText className="w-3.5 h-3.5" />
              Chat with Uploaded PDFs
            </Link>
          </div>

          <div className="space-y-2">
            {results.map((doc) => (
              <div
                key={doc.id}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 rounded-xl bg-emerald-50/60 dark:bg-emerald-500/10 border border-emerald-200/70 dark:border-emerald-500/20"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <FileText className="w-4.5 h-4.5 text-emerald-600 dark:text-emerald-400 shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-100 truncate">
                      {doc.original_filename}
                    </p>
                    <p className="text-xs text-slate-600 dark:text-slate-400">
                      {formatFileSize(doc.file_size)} • {doc.page_count} pages extracted • {doc.chunk_count} vector chunks indexed
                    </p>
                  </div>
                </div>
                <Link
                  to={`/chat?doc=${doc.id}`}
                  className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline"
                >
                  Ask questions →
                </Link>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
