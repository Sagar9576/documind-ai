import React, { useEffect, useState } from 'react';
import {
  Save,
  Sun,
  Moon,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Sliders,
  User,
  Server,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { authApi, extractErrorMessage, systemApi } from '../services/api';

export default function SettingsPage() {
  const { user, updateUserState } = useAuth();
  const { theme, setTheme } = useTheme();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [organization, setOrganization] = useState(user?.organization || '');
  const [chunkSize, setChunkSize] = useState(user?.chunk_size || 800);
  const [chunkOverlap, setChunkOverlap] = useState(user?.chunk_overlap || 150);
  const [topK, setTopK] = useState(user?.top_k || 5);
  const [similarityThreshold, setSimilarityThreshold] = useState(
    user?.similarity_threshold ?? 0.25
  );

  const [health, setHealth] = useState(null);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    systemApi
      .health()
      .then(setHealth)
      .catch(() => {});
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    setSavedMsg('');
    setSaving(true);
    try {
      const updated = await authApi.updateSettings({
        full_name: fullName,
        organization,
        chunk_size: Number(chunkSize),
        chunk_overlap: Number(chunkOverlap),
        top_k: Number(topK),
        similarity_threshold: Number(similarityThreshold),
      });
      updateUserState(updated);
      setSavedMsg('Your profile and RAG pipeline settings have been saved.');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to save settings.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Manage your profile, fine-tune RAG chunking & retrieval quality, and customize appearance.
        </p>
      </div>

      {savedMsg && (
        <div className="flex items-center gap-2.5 p-4 rounded-xl bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-500/30 text-emerald-700 dark:text-emerald-300 text-sm">
          <CheckCircle2 className="w-5 h-5 shrink-0" />
          <span>{savedMsg}</span>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2.5 p-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 text-rose-700 dark:text-rose-300 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        {/* Profile Card */}
        <div className="card-surface p-6 space-y-4">
          <div className="flex items-center gap-2 text-slate-900 dark:text-white font-semibold">
            <User className="w-4.5 h-4.5 text-brand-600" />
            Account Profile
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                Full Name
              </label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                Organization
              </label>
              <input
                type="text"
                value={organization}
                onChange={(e) => setOrganization(e.target.value)}
                placeholder="Company, Law Firm, or University"
                className="input-field"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                Email Address
              </label>
              <input
                type="email"
                value={user?.email || ''}
                disabled
                className="input-field opacity-60 cursor-not-allowed"
              />
            </div>
          </div>
        </div>

        {/* RAG Pipeline Quality Settings */}
        <div className="card-surface p-6 space-y-5">
          <div className="flex items-center gap-2 text-slate-900 dark:text-white font-semibold">
            <Sliders className="w-4.5 h-4.5 text-brand-600" />
            RAG Pipeline Configuration
          </div>

          <div className="grid sm:grid-cols-2 gap-6">
            <div>
              <div className="flex justify-between text-xs font-semibold mb-1.5">
                <span className="text-slate-700 dark:text-slate-300">Chunk Size (characters)</span>
                <span className="text-brand-600 dark:text-brand-400">{chunkSize}</span>
              </div>
              <input
                type="range"
                min="300"
                max="2000"
                step="50"
                value={chunkSize}
                onChange={(e) => setChunkSize(Number(e.target.value))}
                className="w-full accent-brand-600"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Applies to newly uploaded PDFs. Larger chunks retain broader context.
              </p>
            </div>

            <div>
              <div className="flex justify-between text-xs font-semibold mb-1.5">
                <span className="text-slate-700 dark:text-slate-300">Chunk Overlap (characters)</span>
                <span className="text-brand-600 dark:text-brand-400">{chunkOverlap}</span>
              </div>
              <input
                type="range"
                min="0"
                max="400"
                step="25"
                value={chunkOverlap}
                onChange={(e) => setChunkOverlap(Number(e.target.value))}
                className="w-full accent-brand-600"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Preserves sentence continuity across adjacent chunks.
              </p>
            </div>

            <div>
              <div className="flex justify-between text-xs font-semibold mb-1.5">
                <span className="text-slate-700 dark:text-slate-300">Top-K Retrieved Passages</span>
                <span className="text-brand-600 dark:text-brand-400">{topK}</span>
              </div>
              <input
                type="range"
                min="1"
                max="12"
                step="1"
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                className="w-full accent-brand-600"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Maximum matching passages passed as context to the LLM.
              </p>
            </div>

            <div>
              <div className="flex justify-between text-xs font-semibold mb-1.5">
                <span className="text-slate-700 dark:text-slate-300">Minimum Similarity Score</span>
                <span className="text-brand-600 dark:text-brand-400">
                  {Number(similarityThreshold).toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="0.10"
                max="0.75"
                step="0.05"
                value={similarityThreshold}
                onChange={(e) => setSimilarityThreshold(Number(e.target.value))}
                className="w-full accent-brand-600"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Higher thresholds filter weaker matches and reduce hallucinations.
              </p>
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  <Save className="w-4 h-4" />
                  Save Preferences
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Appearance Theme */}
      <div className="card-surface p-6 space-y-4">
        <p className="font-semibold text-slate-900 dark:text-white">Appearance</p>
        <div className="grid grid-cols-2 gap-3 max-w-sm">
          <button
            type="button"
            onClick={() => setTheme('light')}
            className={`flex items-center justify-center gap-2 p-3 rounded-xl border text-sm font-medium transition ${
              theme === 'light'
                ? 'border-brand-500 bg-brand-50 text-brand-700'
                : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
          >
            <Sun className="w-4 h-4" />
            Light Theme
          </button>
          <button
            type="button"
            onClick={() => setTheme('dark')}
            className={`flex items-center justify-center gap-2 p-3 rounded-xl border text-sm font-medium transition ${
              theme === 'dark'
                ? 'border-brand-500 bg-brand-500/15 text-brand-300'
                : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
          >
            <Moon className="w-4 h-4" />
            Dark Theme
          </button>
        </div>
      </div>

      {/* Backend System Diagnostics */}
      {health && (
        <div className="card-surface p-6 space-y-3">
          <div className="flex items-center gap-2 font-semibold text-slate-900 dark:text-white">
            <Server className="w-4.5 h-4.5 text-brand-600" />
            System & AI Provider Status
          </div>
          <div className="grid sm:grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
              <span className="text-slate-400 block">Embedding Model</span>
              <span className="font-mono font-medium text-slate-800 dark:text-slate-200">
                {health.embedding_model}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
              <span className="text-slate-400 block">Active LLM Provider</span>
              <span className="font-mono font-medium text-slate-800 dark:text-slate-200">
                {health.llm_provider} ({health.llm_model})
              </span>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
              <span className="text-slate-400 block">Database Status</span>
              <span className="font-semibold text-emerald-600 dark:text-emerald-400 capitalize">
                {health.database}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
              <span className="text-slate-400 block">Max PDF Upload Size</span>
              <span className="font-medium text-slate-800 dark:text-slate-200">
                {health.max_file_size_mb} MB per file
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
