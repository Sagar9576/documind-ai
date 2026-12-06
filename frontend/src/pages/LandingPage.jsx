import React from 'react';
import { Link } from 'react-router-dom';
import {
  Brain,
  FileSearch,
  ShieldCheck,
  Sparkles,
  BookOpen,
  Scale,
  Building2,
  ArrowRight,
  Sun,
  Moon,
  CheckCircle2,
  Layers,
  Quote,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';

const features = [
  {
    icon: FileSearch,
    title: 'Precision PDF Extraction & Chunking',
    desc: 'PyMuPDF extracts clean page-level text while LangChain splits documents into overlapping semantic chunks that preserve page numbers and metadata.',
  },
  {
    icon: Quote,
    title: 'Grounded Answers with Page Citations',
    desc: 'Every factual statement links back to exact source PDFs, page numbers, and cosine similarity scores. When context is missing, DocuMind refuses to hallucinate.',
  },
  {
    icon: ShieldCheck,
    title: 'Strict Per-User Vector Isolation',
    desc: 'Each account gets its own isolated FAISS vector store and JWT-protected workspace—preventing cross-tenant data leakage across clients and teams.',
  },
  {
    icon: Layers,
    title: 'Interchangeable LLM Providers',
    desc: 'Swap seamlessly between Groq, OpenAI-compatible APIs, Hugging Face Inference, or local Ollama—with transparent Mock Mode for zero-key development.',
  },
];

const useCases = [
  {
    icon: Building2,
    title: 'Enterprises & HR',
    desc: 'Query employee handbooks, SOPs, compliance policies, and quarterly reports in seconds.',
  },
  {
    icon: Scale,
    title: 'Law Firms & Compliance',
    desc: 'Inspect MSAs, SLAs, NDAs, and case briefs with verifiable page-level source excerpts.',
  },
  {
    icon: BookOpen,
    title: 'Colleges & Coaching Institutes',
    desc: 'Let students and faculty explore syllabi, research papers, and study guides interactively.',
  },
];

export default function LandingPage() {
  const { isAuthenticated } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 bg-white/80 dark:bg-slate-950/80 backdrop-blur-lg border-b border-slate-200/70 dark:border-slate-800/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-brand-500 to-violet-600 flex items-center justify-center text-white shadow-md shadow-brand-500/25">
              <Brain className="w-5 h-5" />
            </div>
            <span className="text-lg font-bold tracking-tight">
              DocuMind <span className="text-brand-600 dark:text-brand-400">AI</span>
            </span>
          </Link>

          <div className="flex items-center gap-3">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              aria-label="Toggle color theme"
            >
              {theme === 'dark' ? <Sun className="w-4.5 h-4.5 text-amber-400" /> : <Moon className="w-4.5 h-4.5" />}
            </button>
            {isAuthenticated ? (
              <Link to="/dashboard" className="btn-primary">
                Open Dashboard
                <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary hidden sm:inline-flex">
                  Sign In
                </Link>
                <Link to="/register" className="btn-primary">
                  Get Started Free
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-16 pb-20 sm:pt-24 sm:pb-28">
        <div className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-brand-500/15 via-transparent to-transparent" />
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-brand-50 dark:bg-brand-500/15 border border-brand-200/80 dark:border-brand-500/30 text-brand-700 dark:text-brand-300 text-xs font-semibold mb-6">
            <Sparkles className="w-3.5 h-3.5" />
            Production Retrieval-Augmented Generation (RAG) for PDFs
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white max-w-4xl mx-auto leading-[1.1]">
            Turn Dense PDF Libraries into{' '}
            <span className="bg-gradient-to-r from-brand-600 to-violet-500 bg-clip-text text-transparent">
              Cited, Verifiable Answers
            </span>
          </h1>

          <p className="mt-6 text-base sm:text-lg text-slate-600 dark:text-slate-400 max-w-2xl mx-auto leading-relaxed">
            Upload contracts, handbooks, legal briefs, or course syllabi. DocuMind AI extracts,
            embeds, and retrieves exact passages with page citations—isolated strictly to your account.
          </p>

          <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
            <Link to={isAuthenticated ? '/dashboard' : '/register'} className="btn-primary px-6 py-3 text-base">
              {isAuthenticated ? 'Go to Workspace' : 'Start Analyzing PDFs'}
              <ArrowRight className="w-4.5 h-4.5" />
            </Link>
            <Link to="/login" className="btn-secondary px-6 py-3 text-base">
              Sign In to Existing Account
            </Link>
          </div>

          {/* Pipeline Visualization Card */}
          <div className="mt-14 max-w-4xl mx-auto card-surface p-6 sm:p-8 text-left">
            <p className="text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-brand-400 mb-4">
              End-to-End RAG Architecture Pipeline
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              {[
                ['1. PDF Upload', 'PyMuPDF Validation'],
                ['2. Chunking', 'Metadata + Page #'],
                ['3. Embeddings', 'SentenceTransformers'],
                ['4. Vector DB', 'User-Isolated FAISS'],
                ['5. Retrieval', 'Cosine + Threshold'],
                ['6. Cited LLM', 'Grounded Synthesis'],
              ].map(([step, sub]) => (
                <div
                  key={step}
                  className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/70"
                >
                  <p className="text-xs font-bold text-slate-900 dark:text-white">{step}</p>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">{sub}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Feature Grid */}
      <section className="py-16 border-t border-slate-200/70 dark:border-slate-800/80 bg-white/60 dark:bg-slate-900/30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-2xl sm:text-3xl font-bold">Engineered for Accuracy & Trust</h2>
            <p className="mt-3 text-sm sm:text-base text-slate-600 dark:text-slate-400">
              No black-box guesswork. Inspect every chunk, page citation, and similarity score behind every response.
            </p>
          </div>

          <div className="grid sm:grid-cols-2 gap-6">
            {features.map(({ icon: Icon, title, desc }) => (
              <div key={title} className="card-surface p-6 flex gap-4">
                <div className="w-11 h-11 rounded-xl bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-400 flex items-center justify-center shrink-0">
                  <Icon className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-semibold text-base text-slate-900 dark:text-white">{title}</h3>
                  <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Industry Use Cases */}
      <section className="py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-2xl sm:text-3xl font-bold">Built for High-Stakes Knowledge Teams</h2>
          </div>

          <div className="grid md:grid-cols-3 gap-6">
            {useCases.map(({ icon: Icon, title, desc }) => (
              <div key={title} className="card-surface p-6">
                <div className="w-10 h-10 rounded-xl bg-slate-100 dark:bg-slate-800 text-brand-600 dark:text-brand-400 flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-semibold text-base">{title}</h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{desc}</p>
                <div className="mt-4 flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Ready with sample PDFs included
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 border-t border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500 dark:text-slate-400">
        DocuMind AI • FastAPI + PyMuPDF + Sentence-Transformers + FAISS + React
      </footer>
    </div>
  );
}
