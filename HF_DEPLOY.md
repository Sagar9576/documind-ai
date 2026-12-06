# Deploying DocuMind AI for Free (Hugging Face Spaces + Vercel)

This guide deploys the **FastAPI + PyMuPDF + Sentence-Transformers + FAISS backend** on **Hugging Face Spaces (16 GB RAM Free)** and the **React + Vite frontend** on **Vercel (Free)**.

---

## Step 1: Create a New Hugging Face Docker Space (Backend)

1. Go to https://huggingface.co/new-space
2. Configure your Space:
   - **Space name:** `documind-ai-backend`
   - **License:** `mit`
   - **Select the Space SDK:** **Docker** → choose **Blank**
   - **Space hardware:** **CPU basic · 2 vCPU · 16 GB RAM · Free**
   - **Visibility:** Public (required so your Vercel frontend can reach `/api/*` directly without HF auth cookies)
3. Click **Create Space**.

---

## Step 2: Push the Backend to Your Hugging Face Space

Copy your Space's Git URL (e.g., `https://huggingface.co/spaces/<YOUR_USERNAME>/documind-ai-backend`) and run:

```powershell
cd c:\Users\skku8\Downloads\AI_Driving_Copilot\documind-ai
git init
git add .
git commit -m "Initial commit: DocuMind AI"
git remote add hf https://huggingface.co/spaces/<YOUR_USERNAME>/documind-ai-backend
git push hf main
```

> **Note on HF Space `README.md` Frontmatter:**  
> Hugging Face Spaces requires YAML metadata at the very top of `README.md` on the Space repo:
> ```yaml
> ---
> title: DocuMind AI Backend
> emoji: 🧠
> colorFrom: indigo
> colorTo: purple
> sdk: docker
> app_port: 7860
> pinned: false
> ---
> ```
> When pushing via Git, either add that header to the top of `README.md` or use HF's GitHub sync workflow.

---

## Step 3: Set Environment Variables & Secrets in Hugging Face Space

In your Space → **Settings** → **Variables and secrets**:

- **Secrets** (encrypted, never exposed):
  - `JWT_SECRET_KEY`: a strong random 48-char string (e.g., generated via `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
  - `GROQ_API_KEY`: your free Groq API key from https://console.groq.com/keys *(or `HUGGINGFACE_API_KEY` / `OPENAI_API_KEY`)*
- **Variables**:
  - `APP_ENV` = `production`
  - `DEBUG` = `false`
  - `LLM_PROVIDER` = `auto`
  - `CORS_ORIGINS` = `*` *(temporarily until Vercel is live; then replace with `https://your-app.vercel.app`)*

Wait ~2–3 minutes for Docker build to finish. Your live backend API URL will be:
`https://<YOUR_USERNAME>-documind-ai-backend.hf.space`

Verify it works by opening:
`https://<YOUR_USERNAME>-documind-ai-backend.hf.space/api/health`

*(Optional: Enable **Persistent Storage** in Space Settings or point `DATABASE_URL` to a free Neon/Supabase PostgreSQL database if you want data to survive Space restarts.)*

---

## Step 4: Deploy Frontend on Vercel (Free)

1. Push `documind-ai/` to a GitHub repository (e.g., `https://github.com/<YOUR_USERNAME>/documind-ai`).
2. Go to https://vercel.com/new and import your `documind-ai` repository.
3. Set **Root Directory** to `frontend`.
4. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<YOUR_USERNAME>-documind-ai-backend.hf.space` *(no trailing slash)*
5. Click **Deploy**.
6. Once Vercel gives you your live URL (e.g., `https://documind-ai.vercel.app`), update `CORS_ORIGINS` in your Hugging Face Space Settings to `https://documind-ai.vercel.app`.
