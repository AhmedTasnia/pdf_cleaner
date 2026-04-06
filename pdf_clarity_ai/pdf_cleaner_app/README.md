# 📄 PDF Clarity AI

**Transform poor-quality, scanned, or degraded PDFs into clean, readable text using AI vision.**

Uses Google Gemini or OpenAI GPT-4o to visually read each page, clean OCR errors, reconstruct damaged text, describe images, and report a confidence score per page.

---

## 🚀 Quick Start (Local)

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the app

```bash
streamlit run app.py
```

The app will open at `http://localhost:8501`

### 3. Get your API key

**Google Gemini (Free tier available):**
- Visit: https://aistudio.google.com/app/apikey
- Click "Create API Key"
- Paste it into the sidebar

**OpenAI GPT-4o:**
- Visit: https://platform.openai.com/api-keys
- Click "Create new secret key"
- Paste it into the sidebar

---

## ☁️ Deploy on Streamlit Cloud (For Supervisor)

### Step 1: Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit: PDF Clarity AI"
git remote add origin https://github.com/YOUR_USERNAME/pdf-clarity-ai.git
git push -u origin main
```

### Step 2: Deploy on Streamlit Cloud

1. Go to [https://streamlit.io/cloud](https://streamlit.io/cloud)
2. Sign in with GitHub
3. Click **"New app"**
4. Select your repository: `pdf-clarity-ai`
5. Set main file path: `app.py`
6. Click **"Deploy!"**

Your supervisor can access the app at: `https://YOUR_USERNAME-pdf-clarity-ai-app-XXXXX.streamlit.app`

### Step 3: (Optional) Add secrets for pre-filled API keys

In Streamlit Cloud dashboard → your app → **Settings → Secrets**:

```toml
GEMINI_API_KEY = "AIza..."
OPENAI_API_KEY = "sk-..."
```

Then update `app.py` sidebar section to read:
```python
import os
api_key = st.text_input("API Key", value=os.environ.get("GEMINI_API_KEY", ""), type="password")
```

---

## 📁 Project Structure

```
pdf_cleaner_app/
├── app.py              ← Main Streamlit application
├── requirements.txt    ← Python dependencies
└── README.md           ← This file
```

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🤖 Dual AI Support | Choose between Google Gemini 1.5 Flash or OpenAI GPT-4o |
| 📸 Vision-based | Renders each page as image — works on any PDF type |
| 🧹 AI Cleaning | Fixes OCR errors, reconstructs words, handles noise |
| 📊 Confidence Scoring | Per-page confidence % with color-coded indicators |
| 🖼️ Image Description | Describes charts, diagrams, and images in text |
| 💾 Multi-format Export | Download as .txt, .docx (Word), or .json |
| ⚡ Progress Tracking | Live page-by-page processing with status |
| 📐 Custom Page Range | Process all pages or a specific range |
| 🔧 DPI Control | 100–300 DPI scan resolution slider |

---

## 💡 Tips for Best Results

- **Use 200+ DPI** for better image quality → higher AI accuracy
- **Gemini Flash** is faster and free-tier friendly
- **GPT-4o** tends to be slightly more accurate on very degraded text
- For very long documents, process in **batches** (Custom Range)
- Pages with confidence < 50% are worth reviewing manually

---

## 📊 Understanding Confidence Scores

| Score | Meaning |
|-------|---------|
| 75–100% | ✅ High confidence — text is clean and reliable |
| 50–74% | ⚠️ Medium — mostly readable, minor uncertainty |
| 0–49% | ❌ Low — page was very damaged; review manually |

---

## 🔒 Privacy

- Your PDF is processed **locally on your machine** (or Streamlit Cloud's server)
- Page images are sent to the AI API (Gemini/OpenAI) for extraction
- No data is stored by this app
- Check Gemini/OpenAI's data policies for their retention policies

---

## 🛠️ Troubleshooting

**"Module not found" error:**
```bash
pip install -r requirements.txt --upgrade
```

**Gemini API error (quota):**
- You may have hit the free tier limit. Wait or upgrade plan.

**OpenAI rate limit:**
- Add `time.sleep(1)` between pages or reduce page count per run.

**PDF won't open:**
- Ensure PDF is not password-protected
- Try re-saving the PDF from your viewer first
