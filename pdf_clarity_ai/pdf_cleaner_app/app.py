"""
PDF Clarity AI — Poor Quality PDF Cleaner & Text Extractor
Uses Google Gemini or OpenAI GPT-4o Vision to clean and extract text from scanned/poor PDFs.
"""

import streamlit as st
import fitz  # PyMuPDF
import base64
import io
import json
import time
from pathlib import Path
from PIL import Image
import zipfile

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="PDF Clarity AI",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 800;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
    }
    .sub-header {
        font-size: 1rem;
        color: #6b7280;
        margin-top: 0;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background: white;
        padding: 1rem 1.5rem;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
        border-left: 4px solid #667eea;
        margin-bottom: 1rem;
    }
    .confidence-high { border-left-color: #10b981 !important; }
    .confidence-medium { border-left-color: #f59e0b !important; }
    .confidence-low { border-left-color: #ef4444 !important; }
    .page-result {
        background: #f9fafb;
        border-radius: 10px;
        padding: 1rem;
        margin-bottom: 1rem;
        border: 1px solid #e5e7eb;
    }
    .badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 20px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .badge-green { background: #d1fae5; color: #065f46; }
    .badge-yellow { background: #fef3c7; color: #92400e; }
    .badge-red { background: #fee2e2; color: #991b1b; }
    .stProgress > div > div > div { background-color: #667eea; }
</style>
""", unsafe_allow_html=True)

# ── AI Backends ────────────────────────────────────────────────────────────────

def extract_with_gemini(image_bytes: bytes, api_key: str, page_num: int) -> dict:
    """Use Google Gemini Vision to clean and extract text from a page image."""
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")

        img = Image.open(io.BytesIO(image_bytes))

        prompt = """You are an expert document digitizer. This image is a page from a poor-quality, 
scanned, or degraded PDF document. Your tasks:

1. EXTRACT all readable text from this image, preserving original structure (headings, paragraphs, lists, tables).
2. CLEAN the text: fix OCR-style errors, broken words, garbled characters, and noise.
3. RECONSTRUCT any partially visible words using context.
4. Preserve formatting: use markdown for headings (#), lists (-), bold (**text**), tables (|col|col|).
5. If there is an image/diagram in the page, describe it in [IMAGE: description] format.
6. After the cleaned text, on a NEW LINE add exactly this JSON line:
   {"confidence": <0-100>, "issues_found": ["list of issues you found"], "words_recovered": <count>}

Be thorough. Even if the quality is very poor, extract whatever you can."""

        response = model.generate_content([prompt, img])
        return _parse_ai_response(response.text, page_num, "Gemini")

    except Exception as e:
        return {"page": page_num, "text": "", "confidence": 0,
                "issues": [str(e)], "words_recovered": 0,
                "error": str(e), "provider": "Gemini"}


def extract_with_openai(image_bytes: bytes, api_key: str, page_num: int) -> dict:
    """Use OpenAI GPT-4o Vision to clean and extract text from a page image."""
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)

        b64 = base64.b64encode(image_bytes).decode()

        prompt = """You are an expert document digitizer. This image is a page from a poor-quality, 
scanned, or degraded PDF document. Your tasks:

1. EXTRACT all readable text from this image, preserving original structure (headings, paragraphs, lists, tables).
2. CLEAN the text: fix OCR-style errors, broken words, garbled characters, and noise.
3. RECONSTRUCT any partially visible words using context.
4. Preserve formatting: use markdown for headings (#), lists (-), bold (**text**), tables (|col|col|).
5. If there is an image/diagram, describe it in [IMAGE: description] format.
6. After the cleaned text, on a NEW LINE add exactly this JSON line:
   {"confidence": <0-100>, "issues_found": ["list of issues you found"], "words_recovered": <count>}

Be thorough. Even if the quality is very poor, extract whatever you can."""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url",
                     "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "high"}}
                ]
            }],
            max_tokens=4096,
        )
        return _parse_ai_response(response.choices[0].message.content, page_num, "GPT-4o")

    except Exception as e:
        return {"page": page_num, "text": "", "confidence": 0,
                "issues": [str(e)], "words_recovered": 0,
                "error": str(e), "provider": "GPT-4o"}


def _parse_ai_response(raw: str, page_num: int, provider: str) -> dict:
    """Parse AI response, separating cleaned text from the JSON metadata line."""
    confidence = 75
    issues = []
    words_recovered = 0

    lines = raw.strip().split("\n")
    json_line = None
    text_lines = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("{") and "confidence" in stripped:
            json_line = stripped
        else:
            text_lines.append(line)

    cleaned_text = "\n".join(text_lines).strip()

    if json_line:
        try:
            meta = json.loads(json_line)
            confidence = int(meta.get("confidence", 75))
            issues = meta.get("issues_found", [])
            words_recovered = int(meta.get("words_recovered", 0))
        except Exception:
            pass

    return {
        "page": page_num,
        "text": cleaned_text,
        "confidence": confidence,
        "issues": issues,
        "words_recovered": words_recovered,
        "provider": provider,
        "error": None,
    }


# ── PDF → Images ───────────────────────────────────────────────────────────────

def pdf_to_images(pdf_bytes: bytes, dpi: int = 200) -> list[tuple[int, bytes]]:
    """Convert each PDF page to a JPEG image at the given DPI."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pages = []
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(matrix=mat, colorspace=fitz.csRGB)
        img_bytes = pix.tobytes("jpeg")
        pages.append((i + 1, img_bytes))
    doc.close()
    return pages


def get_pdf_info(pdf_bytes: bytes) -> dict:
    """Get basic metadata about the PDF."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    meta = doc.metadata
    info = {
        "pages": len(doc),
        "title": meta.get("title", "Unknown"),
        "author": meta.get("author", "Unknown"),
        "creator": meta.get("creator", "Unknown"),
        "has_text": False,
        "estimated_quality": "Unknown",
    }
    # Check if PDF has embedded text
    sample_text = ""
    for page in doc:
        sample_text += page.get_text()
    info["has_text"] = len(sample_text.strip()) > 50
    info["estimated_quality"] = "Has embedded text (may be low quality)" if info["has_text"] else "Scanned / Image-only PDF"
    doc.close()
    return info


# ── Export helpers ─────────────────────────────────────────────────────────────

def results_to_docx(results: list[dict]) -> bytes:
    """Export cleaned results to a Word document."""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    doc.core_properties.title = "PDF Clarity AI — Cleaned Document"

    title = doc.add_heading("PDF Clarity AI — Cleaned Document", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    avg_conf = sum(r["confidence"] for r in results) / len(results) if results else 0
    doc.add_paragraph(f"Total Pages: {len(results)}  |  Average Confidence: {avg_conf:.1f}%")
    doc.add_paragraph("")

    for r in results:
        h = doc.add_heading(f"Page {r['page']}", level=2)
        conf = r["confidence"]
        p = doc.add_paragraph(f"Confidence: {conf}%  |  Provider: {r.get('provider','')}")
        p.runs[0].font.color.rgb = RGBColor(16, 185, 129) if conf >= 75 else (
            RGBColor(245, 158, 11) if conf >= 50 else RGBColor(239, 68, 68))

        if r.get("error"):
            doc.add_paragraph(f"⚠ Error: {r['error']}")
        else:
            for line in r["text"].split("\n"):
                if line.strip():
                    doc.add_paragraph(line)

        doc.add_paragraph("")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def results_to_txt(results: list[dict]) -> str:
    """Export cleaned results to plain text."""
    lines = ["PDF CLARITY AI — CLEANED DOCUMENT", "=" * 50, ""]
    for r in results:
        lines.append(f"--- PAGE {r['page']} (Confidence: {r['confidence']}%) ---")
        lines.append(r.get("text", "[No text extracted]"))
        lines.append("")
    return "\n".join(lines)


def confidence_badge(conf: int) -> str:
    if conf >= 75:
        return f'<span class="badge badge-green">✓ {conf}% Confident</span>'
    elif conf >= 50:
        return f'<span class="badge badge-yellow">⚠ {conf}% Medium</span>'
    else:
        return f'<span class="badge badge-red">✗ {conf}% Low</span>'


# ── Sidebar ────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## ⚙️ Configuration")

    provider = st.selectbox(
        "🤖 AI Provider",
        ["Google Gemini", "OpenAI GPT-4o"],
        help="Choose which AI will clean and extract your PDF text"
    )

    if provider == "Google Gemini":
        api_key = st.text_input(
            "Gemini API Key",
            type="password",
            placeholder="AIza...",
            help="Get free key at: https://aistudio.google.com/app/apikey"
        )
        st.caption("🔗 [Get Gemini API Key (Free)](https://aistudio.google.com/app/apikey)")
    else:
        api_key = st.text_input(
            "OpenAI API Key",
            type="password",
            placeholder="sk-...",
            help="Get key at: https://platform.openai.com/api-keys"
        )
        st.caption("🔗 [Get OpenAI API Key](https://platform.openai.com/api-keys)")

    st.divider()

    st.markdown("### 🔧 Processing Settings")

    dpi = st.slider(
        "Scan Resolution (DPI)",
        min_value=100, max_value=300, value=200, step=50,
        help="Higher DPI = better quality but slower. 200 is recommended."
    )

    page_range = st.radio(
        "Pages to Process",
        ["All Pages", "Custom Range"],
    )

    start_page, end_page = 1, None
    if page_range == "Custom Range":
        col1, col2 = st.columns(2)
        with col1:
            start_page = st.number_input("From", min_value=1, value=1)
        with col2:
            end_page = st.number_input("To", min_value=1, value=5)

    st.divider()
    st.markdown("### 📊 About")
    st.info(
        "**PDF Clarity AI** uses vision-based AI to:\n"
        "- Extract text from scanned/poor PDFs\n"
        "- Clean OCR errors and noise\n"
        "- Report confidence per page\n"
        "- Export as Word or Text"
    )

# ── Main UI ────────────────────────────────────────────────────────────────────

st.markdown('<h1 class="main-header">📄 PDF Clarity AI</h1>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Transform poor-quality, scanned PDFs into clean, readable text using AI vision</p>', unsafe_allow_html=True)

uploaded = st.file_uploader(
    "Upload your poor-quality PDF",
    type=["pdf"],
    help="Supports scanned, low-quality, image-based, or damaged PDFs"
)

if uploaded:
    pdf_bytes = uploaded.read()

    # PDF info
    with st.spinner("Analyzing PDF..."):
        info = get_pdf_info(pdf_bytes)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("📄 Total Pages", info["pages"])
    with col2:
        st.metric("🔤 Has Embedded Text", "Yes" if info["has_text"] else "No")
    with col3:
        st.metric("📁 File Size", f"{len(pdf_bytes)/1024:.1f} KB")
    with col4:
        st.metric("🔍 Document Type", "Text+Images" if info["has_text"] else "Scanned")

    st.info(f"**Quality Assessment:** {info['estimated_quality']}")

    # Determine page range
    total_pages = info["pages"]
    if page_range == "All Pages":
        pages_to_process = list(range(1, total_pages + 1))
    else:
        end_page = min(int(end_page), total_pages)
        start_page = max(1, int(start_page))
        pages_to_process = list(range(start_page, end_page + 1))

    st.markdown(f"**Ready to process {len(pages_to_process)} page(s)** using **{provider}**")

    # Process button
    if not api_key:
        st.warning(f"⚠️ Please enter your {provider} API key in the sidebar to continue.")
    else:
        if st.button(f"🚀 Clean & Extract Text ({len(pages_to_process)} pages)", type="primary", use_container_width=True):

            results = []
            errors = 0

            # Convert PDF to images
            with st.spinner(f"Rendering PDF at {dpi} DPI..."):
                all_pages = pdf_to_images(pdf_bytes, dpi=dpi)

            # Filter to selected pages
            selected_pages = [(pn, img) for pn, img in all_pages if pn in pages_to_process]

            progress_bar = st.progress(0)
            status_text = st.empty()
            results_container = st.container()

            for idx, (page_num, img_bytes) in enumerate(selected_pages):
                status_text.markdown(f"🔍 Processing page **{page_num}** of {total_pages}...")

                if provider == "Google Gemini":
                    result = extract_with_gemini(img_bytes, api_key, page_num)
                else:
                    result = extract_with_openai(img_bytes, api_key, page_num)

                results.append(result)

                if result.get("error"):
                    errors += 1

                progress_bar.progress((idx + 1) / len(selected_pages))

                # Show live result
                with results_container:
                    conf = result["confidence"]
                    color_class = "confidence-high" if conf >= 75 else ("confidence-medium" if conf >= 50 else "confidence-low")
                    st.markdown(f"""
                    <div class="metric-card {color_class}">
                        <strong>Page {page_num}</strong> &nbsp; {confidence_badge(conf)}
                        &nbsp;&nbsp; 🔧 <em>{", ".join(result["issues"][:2]) if result["issues"] else "No major issues"}</em>
                        &nbsp;&nbsp; 📝 <em>{result["words_recovered"]} words recovered</em>
                    </div>
                    """, unsafe_allow_html=True)

                time.sleep(0.1)  # Prevent rate limits

            status_text.markdown("✅ **Processing complete!**")
            progress_bar.progress(1.0)

            # ── Summary ────────────────────────────────────────────────────────
            st.divider()
            st.markdown("## 📊 Results Summary")

            avg_conf = sum(r["confidence"] for r in results) / len(results) if results else 0
            total_words = sum(r.get("words_recovered", 0) for r in results)

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("✅ Pages Processed", len(results))
            c2.metric("🎯 Avg Confidence", f"{avg_conf:.1f}%")
            c3.metric("📝 Words Recovered", total_words)
            c4.metric("❌ Errors", errors)

            # Confidence distribution
            high = sum(1 for r in results if r["confidence"] >= 75)
            med = sum(1 for r in results if 50 <= r["confidence"] < 75)
            low = sum(1 for r in results if r["confidence"] < 50)

            st.markdown(
                f"**Page Quality Breakdown:** "
                f'<span class="badge badge-green">High: {high}</span> &nbsp; '
                f'<span class="badge badge-yellow">Medium: {med}</span> &nbsp; '
                f'<span class="badge badge-red">Low: {low}</span>',
                unsafe_allow_html=True
            )

            # ── View Results ───────────────────────────────────────────────────
            st.divider()
            st.markdown("## 📄 Cleaned Text by Page")

            for r in results:
                conf = r["confidence"]
                with st.expander(
                    f"Page {r['page']} — Confidence: {conf}% {'✅' if conf >= 75 else '⚠️' if conf >= 50 else '❌'}",
                    expanded=(conf < 50)
                ):
                    col_a, col_b = st.columns([2, 1])
                    with col_a:
                        if r.get("error"):
                            st.error(f"Error: {r['error']}")
                        else:
                            st.markdown(r["text"] if r["text"] else "_No text could be extracted_")
                    with col_b:
                        st.markdown(f"**Provider:** {r.get('provider','')}")
                        st.markdown(f"**Confidence:** {conf}%")
                        st.progress(conf / 100)
                        if r["issues"]:
                            st.markdown("**Issues found:**")
                            for iss in r["issues"]:
                                st.markdown(f"- {iss}")

            # ── Downloads ─────────────────────────────────────────────────────
            st.divider()
            st.markdown("## 💾 Download Results")

            dl1, dl2 = st.columns(2)

            with dl1:
                txt_data = results_to_txt(results)
                st.download_button(
                    label="📄 Download as Plain Text (.txt)",
                    data=txt_data,
                    file_name=f"cleaned_{uploaded.name.replace('.pdf','')}.txt",
                    mime="text/plain",
                    use_container_width=True,
                )

            with dl2:
                try:
                    docx_data = results_to_docx(results)
                    st.download_button(
                        label="📝 Download as Word Document (.docx)",
                        data=docx_data,
                        file_name=f"cleaned_{uploaded.name.replace('.pdf','')}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        use_container_width=True,
                    )
                except Exception as e:
                    st.warning(f"Word export unavailable: {e}")

            # JSON export
            json_data = json.dumps(results, indent=2, ensure_ascii=False)
            st.download_button(
                label="🗂 Download Full Report (.json)",
                data=json_data,
                file_name=f"report_{uploaded.name.replace('.pdf','')}.json",
                mime="application/json",
                use_container_width=True,
            )

else:
    # Landing state
    st.markdown("""
    ### How it works

    1. **Upload** your poor-quality, scanned, or damaged PDF
    2. **Choose** your AI provider (Gemini or GPT-4o) and enter your API key
    3. **Click Extract** — the app renders each page as an image and sends it to AI
    4. **AI cleans** the text: fixes errors, reconstructs words, describes images
    5. **Download** your clean document as Word, Text, or JSON

    ### Supported Document Types
    - 📸 Scanned physical documents
    - 🖨️ Low-resolution printed PDFs  
    - 📠 Faxed documents converted to PDF
    - 🔄 Documents with mixed text and images
    - 📋 Old/degraded documents with noise

    ### Why AI instead of traditional OCR?
    Traditional OCR (like Tesseract) just reads characters. AI **understands context** — 
    it can reconstruct words it can't fully see, understand table structure, 
    and describe diagrams. This gives you **much higher accuracy** on difficult documents.
    """)
