import os
import io
import shutil
import tempfile
import streamlit as st
from google import genai
from google.genai import types

from dubbing_engine import (
    SPEAKER_PROFILES,
    DRAMA_STYLES,
    check_ffmpeg,
    get_media_duration,
    prepare_media_for_gemini,
    parse_api_keys,
    check_api_key_health,
    analyze_and_translate_drama,
    synthesize_all_segments,
    render_dubbed_video,
    generate_srt,
)

# ==========================================
# 1. Page Config (Mobile-First)
# ==========================================
st.set_page_config(
    page_title="បកប្រែរឿងនិយាយខ្មែរ AI",
    page_icon="🎬",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ==========================================
# 2. Built-in Theme Presets (Zero Purple/Pink)
# ==========================================
THEMES = {
    "💎 ខ្មៅទំនើប & ខៀវបៃតង (CapCut Style)": {
        "app_bg": "linear-gradient(180deg, #0b1117 0%, #101820 100%)",
        "sidebar_bg": "#0e151c",
        "card_bg": "#151f28",
        "card_border": "#243442",
        "text_main": "#f1f5f9",
        "text_sub": "#94a3b8",
        "accent": "#00d4c8",
        "accent_2": "#0ea5e9",
        "btn_text": "#041318",
        "tab_bg": "#111a22",
        "input_bg": "#141e27",
        "hero_bg": "linear-gradient(135deg, #10202b 0%, #0d1620 100%)",
        "shadow": "rgba(0, 212, 200, 0.22)",
    },
    "🖤 ខ្មៅ & មាសប្រណីត (Luxury Gold)": {
        "app_bg": "linear-gradient(180deg, #0c0c0e 0%, #141210 100%)",
        "sidebar_bg": "#11100e",
        "card_bg": "#1a1814",
        "card_border": "#3b3220",
        "text_main": "#faf6ee",
        "text_sub": "#b8ab96",
        "accent": "#eab308",
        "accent_2": "#f59e0b",
        "btn_text": "#171204",
        "tab_bg": "#15130f",
        "input_bg": "#1c1914",
        "hero_bg": "linear-gradient(135deg, #211b10 0%, #13110d 100%)",
        "shadow": "rgba(234, 179, 8, 0.24)",
    },
    "🔴 ខ្មៅ & ក្រហម (Netflix Cinema)": {
        "app_bg": "linear-gradient(180deg, #0b0b0d 0%, #141418 100%)",
        "sidebar_bg": "#111114",
        "card_bg": "#1a1a1f",
        "card_border": "#332225",
        "text_main": "#f8fafc",
        "text_sub": "#a1a1aa",
        "accent": "#e50914",
        "accent_2": "#ff3b30",
        "btn_text": "#ffffff",
        "tab_bg": "#151519",
        "input_bg": "#1c1c22",
        "hero_bg": "linear-gradient(135deg, #231114 0%, #121216 100%)",
        "shadow": "rgba(229, 9, 20, 0.28)",
    },
    "☀️ សភ្លឺស្អាត (Clean Light Mode)": {
        "app_bg": "linear-gradient(180deg, #f8fafc 0%, #eef2f7 100%)",
        "sidebar_bg": "#ffffff",
        "card_bg": "#ffffff",
        "card_border": "#cbd5e1",
        "text_main": "#0f172a",
        "text_sub": "#475569",
        "accent": "#2563eb",
        "accent_2": "#0284c7",
        "btn_text": "#ffffff",
        "tab_bg": "#e2e8f0",
        "input_bg": "#ffffff",
        "hero_bg": "linear-gradient(135deg, #ffffff 0%, #eff6ff 100%)",
        "shadow": "rgba(37, 99, 235, 0.16)",
    },
}

# ==========================================
# 3. Constants & Defaults
# ==========================================
SOURCE_LANGUAGES = [
    "ស្វែងរកស្វ័យប្រវត្តិ (Auto Detect)",
    "ចិន (Chinese)",
    "អង់គ្លេស (English)",
    "ថៃ (Thai)",
    "កូរ៉េ (Korean)",
    "ជប៉ុន (Japanese)",
    "វៀតណាម (Vietnamese)",
]

GEMINI_MODELS = [
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "Custom (បញ្ចូលឈ្មោះម៉ូដែលផ្ទាល់)",
]

GEMINI_TTS_MODELS = [
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
]

CHAT_MODES = {
    "🎬 ជំនួយការកែស្គ្រីបរឿង (Drama Script Polisher)": (
        "You are an expert Khmer drama dubbing scriptwriter. Help the user refine, rewrite, "
        "or localize drama dialogues into natural, punchy, expressive Khmer suitable for voice acting."
    ),
    "🔥 សរសេរ Caption & ចំណងជើង TikTok / FB / YouTube": (
        "You are a viral social media strategist for Khmer drama recap and dubbing pages. "
        "Create catchy Khmer titles, hooks, descriptions, and hashtags for TikTok, Facebook Reels, and YouTube."
    ),
    "🤖 ជីមីណាយឆាតទូទៅ (General Assistant)": (
        "You are a helpful, witty, and intelligent AI assistant. Respond naturally in Khmer unless asked otherwise."
    ),
}


# ==========================================
# 4. State & Secrets Helpers
# ==========================================
def get_secret_keys() -> str:
    """Load GEMINI_API_KEYS or GEMINI_API_KEY from Streamlit Secrets or env."""
    found = []
    try:
        if "GEMINI_API_KEYS" in st.secrets:
            val = st.secrets["GEMINI_API_KEYS"]
            if isinstance(val, list):
                found.extend([str(k).strip() for k in val if str(k).strip()])
            else:
                found.append(str(val).strip())
        if "GEMINI_API_KEY" in st.secrets:
            found.append(str(st.secrets["GEMINI_API_KEY"]).strip())
    except Exception:
        pass
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        found.append(env_key)
    return "\n".join(found)


def init_state():
    defaults = {
        "theme_name": list(THEMES.keys())[0],
        "user_keys_text": "",
        "segments": [],
        "source_video_bytes": None,
        "source_video_name": "",
        "video_duration": 0.0,
        "dubbed_video_bytes": None,
        "dubbed_video_name": "",
        "last_fallback_count": 0,
        "chat_messages": [],
        "pending_chat_prompt": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def apply_theme_css(theme: dict):
    """Apply clean, uncropped mobile-first CSS for the selected color theme."""
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Khmer:wght@400;500;600;700;800&display=swap');

            html, body, [class*="css"], .stTextInput, .stTextArea, .stSelectbox, .stButton, .stMarkdown, .stRadio {{
                font-family: 'Noto Sans Khmer', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
            }}

            .stApp {{
                background: {theme["app_bg"]};
                color: {theme["text_main"]};
            }}

            section[data-testid="stSidebar"] {{
                background-color: {theme["sidebar_bg"]};
                border-right: 1px solid {theme["card_border"]};
            }}

            /* Proper top spacing so Streamlit toolbar never cuts off the header */
            .block-container {{
                padding-top: 3.1rem !important;
                padding-bottom: 3.5rem !important;
                padding-left: 1rem !important;
                padding-right: 1rem !important;
                max-width: 780px;
            }}

            /* Clean Modern Hero Banner */
            .hero-box {{
                background: {theme["hero_bg"]};
                border: 1.5px solid {theme["accent"]};
                border-radius: 16px;
                padding: 1.2rem 1.25rem;
                text-align: center;
                margin-bottom: 1.1rem;
                box-shadow: 0 8px 24px {theme["shadow"]};
            }}

            .hero-box h1 {{
                margin: 0;
                font-size: 1.45rem;
                font-weight: 800;
                color: {theme["accent"]};
                line-height: 1.45;
            }}

            .hero-box p {{
                margin: 0.35rem 0 0 0;
                font-size: 0.9rem;
                color: {theme["text_sub"]};
            }}

            /* Clean Card */
            .glass-card {{
                background: {theme["card_bg"]};
                border: 1px solid {theme["card_border"]};
                border-radius: 14px;
                padding: 1rem 1.1rem;
                margin-bottom: 0.9rem;
            }}

            /* Primary Action Button */
            div.stButton > button[kind="primary"], div.stDownloadButton > button[kind="primary"] {{
                background: linear-gradient(90deg, {theme["accent"]}, {theme["accent_2"]}) !important;
                color: {theme["btn_text"]} !important;
                border: none !important;
                border-radius: 12px !important;
                min-height: 48px !important;
                font-weight: 700 !important;
                font-size: 0.98rem !important;
                box-shadow: 0 4px 14px {theme["shadow"]} !important;
            }}

            div.stButton > button[kind="secondary"], div.stDownloadButton > button {{
                background: {theme["card_bg"]} !important;
                color: {theme["text_main"]} !important;
                border: 1px solid {theme["card_border"]} !important;
                border-radius: 12px !important;
                min-height: 46px !important;
                font-weight: 600 !important;
            }}

            /* Navigation Tabs */
            .stTabs [data-baseweb="tab-list"] {{
                gap: 6px;
                background: {theme["tab_bg"]};
                padding: 6px;
                border-radius: 12px;
                border: 1px solid {theme["card_border"]};
            }}

            .stTabs [data-baseweb="tab"] {{
                flex: 1;
                justify-content: center;
                border-radius: 9px !important;
                padding: 9px 8px !important;
                font-weight: 600 !important;
                font-size: 0.92rem !important;
                color: {theme["text_sub"]} !important;
            }}

            .stTabs [aria-selected="true"] {{
                background: {theme["accent"]} !important;
                color: {theme["btn_text"]} !important;
                font-weight: 700 !important;
            }}

            /* Labels & Captions */
            label, .stMarkdown p, .stRadio label {{
                color: {theme["text_main"]} !important;
            }}

            /* Progress Bar */
            .stProgress > div > div > div > div {{
                background: linear-gradient(90deg, {theme["accent"]}, {theme["accent_2"]}) !important;
            }}

            /* Speaker Badge */
            .speaker-badge {{
                display: inline-block;
                padding: 2px 10px;
                border-radius: 999px;
                font-size: 0.78rem;
                font-weight: 700;
                background: {theme["accent"]};
                color: {theme["btn_text"]};
                margin-right: 6px;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def stream_chat(api_keys, model_name, system_instruction, messages):
    """Stream reply from Gemini Chat with multi-key failover."""
    last_err = None
    contents = [
        types.Content(
            role=("user" if m["role"] == "user" else "model"),
            parts=[types.Part.from_text(text=m["content"])],
        )
        for m in messages
    ]
    for key in api_keys:
        try:
            client = genai.Client(api_key=key)
            stream = client.models.generate_content_stream(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.75,
                ),
            )
            for chunk in stream:
                if chunk.text:
                    yield chunk.text
            return
        except Exception as e:
            last_err = e
            continue
    raise RuntimeError(f"Gemini Chat មានបញ្ហា៖ {last_err}")


init_state()
secret_keys_str = get_secret_keys()

# ==========================================
# 5. Sidebar: Theme, API Keys, Models & Voice
# ==========================================
with st.sidebar:
    st.markdown("## 🎨 ពណ៌កម្មវិធី (Theme)")
    st.selectbox(
        "ជ្រើសរើសពណ៌ដែលអ្នកចូលចិត្ត",
        options=list(THEMES.keys()),
        key="theme_name",
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("## ⚙️ ការកំណត់ប្រព័ន្ធ")
    st.caption("ដាក់ Gemini API Key ១ ឬច្រើន (១ បន្ទាត់ = ១ Key) ដើម្បីការពារការជាប់ Quota!")

    st.session_state.user_keys_text = st.text_area(
        "🔑 Gemini API Keys",
        value=st.session_state.user_keys_text,
        height=95,
        placeholder="AIzaSy...\nAIzaSy... (ទុកទំនេរបើដាក់ក្នុង Secrets)",
    )

    active_keys = parse_api_keys(st.session_state.user_keys_text) or parse_api_keys(secret_keys_str)

    if active_keys:
        src_note = "Secrets" if not parse_api_keys(st.session_state.user_keys_text) else "បញ្ចូលផ្ទាល់"
        st.success(f"✅ មាន API Key ចំនួន {len(active_keys)} ({src_note})")
    else:
        st.warning("⚠️ មិនទាន់មាន Gemini API Key ទេ")
        st.markdown("[👉 យក Gemini API Key នៅ Google AI Studio](https://aistudio.google.com/apikey)")

    selected_model_opt = st.selectbox("🧠 ម៉ូដែលបកប្រែ & ឆាត", GEMINI_MODELS, index=0)
    if selected_model_opt.startswith("Custom"):
        model_name = st.text_input("Model ID", value="gemini-4-hydrogen").strip()
    else:
        model_name = selected_model_opt

    if active_keys and st.button("🩺 ពិនិត្យសុខភាព API Keys", use_container_width=True):
        for idx, k in enumerate(active_keys, start=1):
            ok, msg = check_api_key_health(k, model_name="gemini-3.5-flash-lite")
            masked = f"{k[:6]}...{k[-4:]}" if len(k) > 12 else "***"
            if ok:
                st.success(f"Key #{idx} ({masked}): {msg}")
            else:
                st.error(f"Key #{idx} ({masked}): {msg}")

    st.divider()
    st.markdown("### 🎙️ ប្រព័ន្ធសំឡេង AI (TTS)")
    voice_engine_choice = st.radio(
        "ជ្រើសប្រព័ន្ធសំឡេងខ្មែរ",
        [
            "⚡ Edge-TTS ឥតគិតថ្លៃ (7 សំឡេងតួអង្គ លឿន & ស្ថិរភាព)",
            "🌟 Gemini 3.8 AI Voice (សំឡេងធម្មជាតិ មានមនោសញ្ចេតនា)",
        ],
        index=0,
        help="Gemini 3.8 AI Voice បញ្ចេញសំឡេងមានអារម្មណ៍ខ្លាំង (បើជាប់ Quota នឹងប្តូរទៅ Edge-TTS ស្វ័យប្រវត្តិ)។",
    )
    voice_engine = "gemini" if voice_engine_choice.startswith("🌟") else "edge"

    tts_model_name = GEMINI_TTS_MODELS[0]
    if voice_engine == "gemini":
        tts_model_name = st.selectbox("ម៉ូដែលសំឡេង Gemini TTS", GEMINI_TTS_MODELS, index=0)

    st.divider()
    st.markdown(
        """
        **📱 ប្រើលើទូរស័ព្ទដូច App៖**
        - **iPhone:** Safari → Share → *Add to Home Screen*
        - **Android:** Chrome → ⋮ → *Add to Home screen*
        """
    )

# Apply selected theme CSS immediately
apply_theme_css(THEMES[st.session_state.theme_name])

# ==========================================
# 6. Hero Header + Quick Theme Switcher Bar
# ==========================================
st.markdown(
    """
    <div class="hero-box">
        <h1>🎬 បកប្រែរឿងនិយាយខ្មែរ AI</h1>
        <p>បកប្រែរឿង បំបែកតួប្រុស-ស្រី បញ្ចូលសំឡេងខ្មែរស្វ័យប្រវត្តិ & ជីមីណាយឆាត លើទូរស័ព្ទ</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Quick Theme Switcher right on the main screen (1 tap to change look)
with st.expander("🎨 ប្តូរពណ៌ផ្ទៃកម្មវិធី (ចុចជ្រើសពណ៌ផ្សេង)", expanded=False):
    cols_t = st.columns(2)
    for idx, t_name in enumerate(THEMES.keys()):
        with cols_t[idx % 2]:
            btn_type = "primary" if st.session_state.theme_name == t_name else "secondary"
            if st.button(t_name, key=f"quick_theme_{idx}", type=btn_type, use_container_width=True):
                st.session_state.theme_name = t_name
                st.rerun()

if not check_ffmpeg():
    st.error(
        "❌ **រកមិនឃើញ `ffmpeg` នៅលើម៉ាស៊ីនទេ!** — សូមប្រាកដថាមានឯកសារ `packages.txt` (មានពាក្យ `ffmpeg`) លើ GitHub។"
    )

if not active_keys:
    st.info(
        "🔑 **សូមបញ្ចូល Gemini API Key ជាមុនសិន** — ចុចសញ្ញា **>>** នៅជ្រុងខាងលើឆ្វេង ដើម្បីបើក Sidebar ហើយបិទភ្ជាប់ Key (ឬដាក់ក្នុង Streamlit Secrets)។"
    )

# ==========================================
# 7. Main Tabs
# ==========================================
tab_dub, tab_edit, tab_chat = st.tabs([
    "🎬 បកប្រែ & បញ្ចូលសំឡេង",
    "📝 កែស្គ្រីប & ដូរតួ",
    "💬 ជីមីណាយឆាត",
])

# ------------------------------------------
# TAB 1: AUTO DRAMA DUBBING
# ------------------------------------------
with tab_dub:
    uploaded_video = st.file_uploader(
        "📁 ជ្រើសរើសវីដេអូរឿងពីទូរស័ព្ទ (MP4, MOV, MKV, WEBM)",
        type=["mp4", "mov", "mkv", "webm"],
        help="ណែនាំវីដេអូខ្លីៗ ១ ទៅ ៥ នាទី (ក្រោម 100MB) ដើម្បីឱ្យរត់លឿន និងមិនពេញ RAM លើ Streamlit Cloud។",
    )

    if uploaded_video is not None:
        raw_bytes = uploaded_video.getvalue()
        if st.session_state.source_video_name != uploaded_video.name or st.session_state.source_video_bytes is None:
            st.session_state.source_video_bytes = raw_bytes
            st.session_state.source_video_name = uploaded_video.name
            st.session_state.dubbed_video_bytes = None
            st.session_state.segments = []

        size_mb = len(raw_bytes) / (1024 * 1024)
        st.caption(f"🎞️ ឯកសារ៖ **{uploaded_video.name}** ({size_mb:.1f} MB)")
        with st.expander("👁️ មើលវីដេអូដើម (Preview)", expanded=False):
            st.video(raw_bytes)

    col1, col2 = st.columns(2)
    with col1:
        source_lang = st.selectbox("🗣️ ភាសាដើមក្នុងរឿង", SOURCE_LANGUAGES, index=0)
    with col2:
        selected_style = st.selectbox("🎭 រចនាបថបកប្រែរឿង", list(DRAMA_STYLES.keys()), index=0)

    col3, col4 = st.columns(2)
    with col3:
        bgm_vol = st.slider("🎵 សំឡេងរឿងដើម (BGM %)", 0, 60, 18, step=2) / 100.0
    with col4:
        voice_vol = st.slider("🔊 កម្រិតសំឡេងបញ្ចូលខ្មែរ (%)", 80, 180, 130, step=5) / 100.0

    use_video_vision = st.toggle(
        "👁️ ឱ្យ Gemini មើលរូបភាពក្នុងវីដេអូផង (ជួយបំបែកតួប្រុស/ស្រីកាន់តែច្បាស់ តែយឺតជាងបន្តិច)",
        value=False,
    )

    btn_full, btn_script_only = st.columns([2.2, 1.3])
    with btn_full:
        run_full_auto = st.button("🚀 បកប្រែ & បញ្ចូលសំឡេងខ្មែរ (Full Auto)", type="primary", use_container_width=True)
    with btn_script_only:
        run_script_only = st.button("📝 បកប្រែតែស្គ្រីបសិន", use_container_width=True)

    if run_full_auto or run_script_only:
        if not active_keys:
            st.error("សូមបញ្ចូល Gemini API Key ក្នុង Sidebar ជាមុនសិន!")
        elif not check_ffmpeg():
            st.error("រកមិនឃើញ ffmpeg នៅលើប្រព័ន្ធទេ។")
        elif st.session_state.source_video_bytes is None:
            st.warning("សូមជ្រើសរើសវីដេអូរឿងជាមុនសិន!")
        else:
            status_box = st.empty()
            prog_bar = st.progress(0.0)
            work_dir = tempfile.mkdtemp(prefix="khmer_dub_")
            try:
                ext = os.path.splitext(st.session_state.source_video_name)[1] or ".mp4"
                input_video_path = os.path.join(work_dir, f"input{ext}")
                with open(input_video_path, "wb") as f:
                    f.write(st.session_state.source_video_bytes)

                vid_dur = get_media_duration(input_video_path)
                st.session_state.video_duration = vid_dur

                status_box.info("🎧 ជំហាន ១/៣៖ កំពុងដកសំឡេងដើមចេញពីវីដេអូ...")
                prog_bar.progress(0.10)
                ai_media_path, ai_mime = prepare_media_for_gemini(
                    input_video_path, work_dir, include_video=use_video_vision
                )

                def _on_status(msg: str):
                    status_box.info(msg)

                prog_bar.progress(0.22)
                segments = analyze_and_translate_drama(
                    media_path=ai_media_path,
                    mime_type=ai_mime,
                    video_duration=vid_dur,
                    api_keys=active_keys,
                    model_name=model_name,
                    source_language=source_lang,
                    style_instruction=DRAMA_STYLES[selected_style],
                    status_callback=_on_status,
                )
                st.session_state.segments = segments
                prog_bar.progress(0.45)

                if run_script_only:
                    prog_bar.progress(1.0)
                    status_box.success(
                        f"✅ បកប្រែស្គ្រីបរួចរាល់ចំនួន **{len(segments)} ប្រយោគ**! ចូលទៅផ្ទាំង **'📝 កែស្គ្រីប & ដូរតួ'** ដើម្បីកែសម្រួល រួចចុចបញ្ចូលសំឡេង។"
                    )
                else:
                    def _on_tts_progress(frac: float, msg: str):
                        status_box.info(msg)
                        prog_bar.progress(0.45 + frac * 0.38)

                    dub_clips, fb_count = synthesize_all_segments(
                        segments=segments,
                        work_dir=work_dir,
                        voice_engine=voice_engine,
                        api_keys=active_keys,
                        video_duration=vid_dur,
                        tts_model=tts_model_name,
                        progress_callback=_on_tts_progress,
                    )
                    st.session_state.last_fallback_count = fb_count

                    prog_bar.progress(0.86)
                    base_name = os.path.splitext(st.session_state.source_video_name)[0]
                    out_mp4 = os.path.join(work_dir, f"{base_name}_khmer_dub.mp4")

                    render_dubbed_video(
                        video_path=input_video_path,
                        dub_clips=dub_clips,
                        output_mp4=out_mp4,
                        work_dir=work_dir,
                        bgm_volume=bgm_vol,
                        voice_volume=voice_vol,
                        status_callback=_on_status,
                    )

                    with open(out_mp4, "rb") as f:
                        st.session_state.dubbed_video_bytes = f.read()
                    st.session_state.dubbed_video_name = f"{base_name}_KhmerAI.mp4"

                    prog_bar.progress(1.0)
                    extra_note = (
                        f" (មាន {fb_count} ប្រយោគបានប្តូរទៅ Edge-TTS ដោយស្វ័យប្រវត្តិ)"
                        if fb_count > 0
                        else ""
                    )
                    status_box.success(
                        f"🎉 បកប្រែ និងបញ្ចូលសំឡេងខ្មែររួចរាល់ ({len(segments)} ប្រយោគ)!{extra_note}"
                    )

            except Exception as e:
                status_box.error(f"❌ មានបញ្ហា៖ {e}")
            finally:
                shutil.rmtree(work_dir, ignore_errors=True)

    if st.session_state.dubbed_video_bytes:
        st.markdown("### 🎉 វីដេអូបញ្ចូលសំឡេងខ្មែររួចរាល់")
        st.video(st.session_state.dubbed_video_bytes)

        d_col1, d_col2 = st.columns(2)
        with d_col1:
            st.download_button(
                label="⬇️ ទាញយកវីដេអូ (.MP4)",
                data=st.session_state.dubbed_video_bytes,
                file_name=st.session_state.dubbed_video_name or "khmer_dubbed.mp4",
                mime="video/mp4",
                type="primary",
                use_container_width=True,
            )
        with d_col2:
            srt_content = generate_srt(st.session_state.segments)
            srt_name = os.path.splitext(st.session_state.dubbed_video_name or "sub")[0] + ".srt"
            st.download_button(
                label="📄 ទាញយក Subtitle (.SRT)",
                data=srt_content.encode("utf-8"),
                file_name=srt_name,
                mime="text/plain",
                use_container_width=True,
            )

        if st.button("🔥 ផ្ញើស្គ្រីបទៅ Gemini Chat ដើម្បីសរសេរ Caption ផុស TikTok / FB", use_container_width=True):
            script_preview = "\n".join(
                [f"[{s['speaker']}] {s['khmer']}" for s in st.session_state.segments[:35]]
            )
            st.session_state.pending_chat_prompt = (
                "ខាងក្រោមនេះជាស្គ្រីបសន្ទនានៃរឿងភាគខ្លីដែលទើបបកប្រែរួច។ "
                "សូមជួយសរសេរចំណងជើងទាក់ទាញ ៣ ជម្រើស, Caption ខ្លីៗទាក់ភ្នែក និង Hashtag សម្រាប់ផុស TikTok និង Facebook Reels ជាភាសាខ្មែរ៖\n\n"
                f"{script_preview}"
            )
            st.toast("បានបញ្ជូនស្គ្រីបទៅផ្ទាំង '💬 ជីមីណាយឆាត' រួចរាល់! សូមចុចលើ Tab ជីមីណាយឆាត។", icon="✨")


# ------------------------------------------
# TAB 2: SCRIPT EDITOR & RE-DUB
# ------------------------------------------
with tab_edit:
    if not st.session_state.segments:
        st.info("📝 មិនទាន់មានស្គ្រីបនៅឡើយទេ។ សូម Upload វីដេអូហើយចុចបកប្រែនៅផ្ទាំង **'🎬 បកប្រែ & បញ្ចូលសំឡេង'** ជាមុនសិន។")
    else:
        st.markdown(f"#### 🎭 កែសម្រួលស្គ្រីបសន្ទនា ({len(st.session_state.segments)} ប្រយោគ)")
        st.caption("អ្នកអាចកែពាក្យខ្មែរ ឬប្តូរសំឡេងតួអង្គ (M1/M2/M3/F1/F2/F3/N) រួចចុចបង្កើតសំឡេងឡើងវិញដោយមិនបាច់បកប្រែម្តងទៀត!")

        speaker_keys = list(SPEAKER_PROFILES.keys())
        updated_segments = []

        for idx, seg in enumerate(st.session_state.segments):
            with st.container():
                top_l, top_r = st.columns([1.4, 2.2], vertical_alignment="center")
                with top_l:
                    st.markdown(
                        f"<span class='speaker-badge'>#{idx + 1}</span> ⏱️ `{seg['start']:.2f}s → {seg['end']:.2f}s`",
                        unsafe_allow_html=True,
                    )
                with top_r:
                    cur_spk = seg.get("speaker", "M1")
                    spk_index = speaker_keys.index(cur_spk) if cur_spk in speaker_keys else 0
                    new_spk = st.selectbox(
                        f"តួអង្គ #{idx + 1}",
                        options=speaker_keys,
                        index=spk_index,
                        format_func=lambda k: SPEAKER_PROFILES[k]["label"],
                        key=f"spk_{idx}",
                        label_visibility="collapsed",
                    )

                if seg.get("original"):
                    st.caption(f"ដើម៖ {seg['original']}")

                new_kh = st.text_area(
                    f"ពាក្យខ្មែរ #{idx + 1}",
                    value=seg["khmer"],
                    height=68,
                    key=f"kh_{idx}",
                    label_visibility="collapsed",
                )

                updated_segments.append({
                    "start": seg["start"],
                    "end": seg["end"],
                    "speaker": new_spk,
                    "emotion": seg.get("emotion", "natural"),
                    "original": seg.get("original", ""),
                    "khmer": new_kh.strip(),
                })
                st.divider()

        st.session_state.segments = updated_segments

        c_redub, c_srt = st.columns([2, 1])
        with c_redub:
            redub_clicked = st.button("🎙️ បញ្ចូលសំឡេងឡើងវិញតាមស្គ្រីបដែលបានកែ", type="primary", use_container_width=True)
        with c_srt:
            st.download_button(
                "📄 ទាញយក .SRT",
                data=generate_srt(updated_segments).encode("utf-8"),
                file_name="edited_khmer_subtitles.srt",
                mime="text/plain",
                use_container_width=True,
            )

        if redub_clicked:
            if st.session_state.source_video_bytes is None:
                st.error("មិនមានវីដេអូដើមក្នុងអង្គចងចាំទេ សូម Upload វីដេអូម្តងទៀត។")
            else:
                status_box2 = st.empty()
                prog2 = st.progress(0.0)
                work_dir = tempfile.mkdtemp(prefix="khmer_redub_")
                try:
                    ext = os.path.splitext(st.session_state.source_video_name)[1] or ".mp4"
                    input_video_path = os.path.join(work_dir, f"input{ext}")
                    with open(input_video_path, "wb") as f:
                        f.write(st.session_state.source_video_bytes)

                    def _on_tts2(frac: float, msg: str):
                        status_box2.info(msg)
                        prog2.progress(frac * 0.78)

                    dub_clips, fb_count = synthesize_all_segments(
                        segments=updated_segments,
                        work_dir=work_dir,
                        voice_engine=voice_engine,
                        api_keys=active_keys,
                        video_duration=st.session_state.video_duration,
                        tts_model=tts_model_name,
                        progress_callback=_on_tts2,
                    )

                    base_name = os.path.splitext(st.session_state.source_video_name)[0]
                    out_mp4 = os.path.join(work_dir, f"{base_name}_edited_dub.mp4")

                    render_dubbed_video(
                        video_path=input_video_path,
                        dub_clips=dub_clips,
                        output_mp4=out_mp4,
                        work_dir=work_dir,
                        bgm_volume=bgm_vol,
                        voice_volume=voice_vol,
                        status_callback=lambda m: status_box2.info(m),
                    )
                    with open(out_mp4, "rb") as f:
                        st.session_state.dubbed_video_bytes = f.read()
                    st.session_state.dubbed_video_name = f"{base_name}_KhmerAI_Edited.mp4"

                    prog2.progress(1.0)
                    status_box2.success("🎉 បង្កើតវីដេអូសំឡេងថ្មីរួចរាល់! សូមមើល និងទាញយកខាងក្រោម៖")
                    st.video(st.session_state.dubbed_video_bytes)
                    st.download_button(
                        "⬇️ ទាញយកវីដេអូថ្មី (.MP4)",
                        data=st.session_state.dubbed_video_bytes,
                        file_name=st.session_state.dubbed_video_name,
                        mime="video/mp4",
                        type="primary",
                        use_container_width=True,
                    )
                except Exception as e:
                    status_box2.error(f"❌ មានបញ្ហា៖ {e}")
                finally:
                    shutil.rmtree(work_dir, ignore_errors=True)


# ------------------------------------------
# TAB 3: GEMINI CHAT
# ------------------------------------------
with tab_chat:
    ch_col1, ch_col2 = st.columns([3.5, 1.2], vertical_alignment="bottom")
    with ch_col1:
        selected_chat_mode = st.selectbox("តួនាទីជីមីណាយឆាត", list(CHAT_MODES.keys()), label_visibility="collapsed")
    with ch_col2:
        if st.button("🧹 ឆាតថ្មី", use_container_width=True):
            st.session_state.chat_messages = []
            st.session_state.pending_chat_prompt = ""
            st.rerun()

    if not st.session_state.chat_messages:
        st.markdown(
            """
            <div class="glass-card" style="text-align:center;">
                <p style="font-size: 1.05rem; font-weight: 700; margin-bottom: 0.35rem;">✨ ជីមីណាយឆាតសម្រាប់អ្នកបកប្រែរឿង</p>
                <p style="font-size: 0.9rem; opacity: 0.85; margin: 0;">
                    សួរ Gemini ជួយសម្រួលពាក្យសន្ទនាឱ្យពិរោះ បកប្រែពាក្យពិបាក ឬសរសេរ Caption ទាក់ទាញសម្រាប់ផុសរឿងភាគ!
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_prompt = st.chat_input("វាយសារសួរ Gemini នៅទីនេះ...")
    if not user_prompt and st.session_state.pending_chat_prompt:
        user_prompt = st.session_state.pending_chat_prompt
        st.session_state.pending_chat_prompt = ""

    if user_prompt:
        if not active_keys:
            st.error("សូមបញ្ចូល Gemini API Key ក្នុង Sidebar ជាមុនសិន!")
        else:
            st.session_state.chat_messages.append({"role": "user", "content": user_prompt})
            with st.chat_message("user"):
                st.markdown(user_prompt)

            with st.chat_message("assistant"):
                try:
                    reply = st.write_stream(
                        stream_chat(
                            api_keys=active_keys,
                            model_name=model_name,
                            system_instruction=CHAT_MODES[selected_chat_mode],
                            messages=st.session_state.chat_messages,
                        )
                    )
                    st.session_state.chat_messages.append({"role": "assistant", "content": reply})
                except Exception as e:
                    st.error(f"❌ មានបញ្ហា៖ {e}")
