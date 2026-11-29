import os
import re
import io
import json
import math
import wave
import time
import base64
import shutil
import asyncio
import tempfile
import subprocess
from typing import List, Dict, Tuple, Optional, Callable

import edge_tts
import streamlit as st
from google import genai
from google.genai import types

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
# 2. Color Themes (4 Clean Presets)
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
        "hero_bg": "linear-gradient(135deg, #ffffff 0%, #eff6ff 100%)",
        "shadow": "rgba(37, 99, 235, 0.16)",
    },
}

# ==========================================
# 3. Speaker Profiles, Styles & Models
# ==========================================
SPEAKER_PROFILES = {
    "M1": {
        "label": "👨 តួប្រុសឯក (M1)",
        "edge_voice": "km-KH-PisethNeural",
        "pitch_factor": 1.00,
        "gemini_voice": "Fenrir",
    },
    "M2": {
        "label": "🧔 តួប្រុសរង / សំឡេងធ្ងន់ (M2)",
        "edge_voice": "km-KH-PisethNeural",
        "pitch_factor": 0.89,
        "gemini_voice": "Charon",
    },
    "M3": {
        "label": "👦 តួប្រុសក្មេង / រហ័ស (M3)",
        "edge_voice": "km-KH-PisethNeural",
        "pitch_factor": 1.09,
        "gemini_voice": "Puck",
    },
    "F1": {
        "label": "👩 តួស្រីឯក (F1)",
        "edge_voice": "km-KH-SreymomNeural",
        "pitch_factor": 1.00,
        "gemini_voice": "Aoede",
    },
    "F2": {
        "label": "💃 តួស្រីរង / កាច-ខ្ពស់ (F2)",
        "edge_voice": "km-KH-SreymomNeural",
        "pitch_factor": 1.08,
        "gemini_voice": "Kore",
    },
    "F3": {
        "label": "👵 តួស្រីចាស់ / សុភាព (F3)",
        "edge_voice": "km-KH-SreymomNeural",
        "pitch_factor": 0.90,
        "gemini_voice": "Leda",
    },
    "N": {
        "label": "🎙️ អ្នករៀបរាប់ (Narrator)",
        "edge_voice": "km-KH-PisethNeural",
        "pitch_factor": 0.95,
        "gemini_voice": "Zubenelgenubi",
    },
}

DRAMA_STYLES = {
    "🔥 សន្ទនាធម្មជាតិ & លេងសើច/ឈ្លោះគ្នា (រឿងភាគខ្លី)": (
        "Translate into expressive, natural, lively spoken Khmer used in modern drama dubbing. "
        "Capture banter, sarcasm, anger, teasing, and emotions naturally (e.g., ឯង/ខ្ញុំ, បង/អូន, លោក/នាង, ហ៊ើយ, ម៉េចអញ្ចឹង). "
        "Keep each Khmer line concise so it fits naturally within the speaking duration."
    ),
    "🏮 រឿងបុរាណចិន / គុននិយម (Ancient Drama)": (
        "Translate into authentic Khmer historical/ancient drama dubbing style "
        "(e.g., ម្ចាស់បង, ព្រះនាង, ទូលបង្គំ, លោកម្ចាស់, អ្នកនាង, ហ៊ានណាស់). "
        "Keep lines dramatic, punchy, and easy to speak aloud within the timestamp."
    ),
    "💕 មនោសញ្ចេតនា / ស្នេហា (Romance)": (
        "Translate into warm, emotional, soft spoken Khmer suitable for romantic dramas. "
        "Use natural intimate pronouns (បង/អូន) and heartfelt phrasing."
    ),
    "💼 ផ្លូវការ / ឯកសារ / ព័ត៌មាន (Formal & Clean)": (
        "Translate into clear, polite, accurate spoken Khmer suitable for documentaries, news, or narration."
    ),
}

AUDIO_MIX_MODES = {
    "🔇 បិទសំឡេងដើមទាំងស្រុង (លឺតែសំឡេងខ្មែរច្បាស់ ១០០%)": "mute",
    "🎧 បន្ថយសំឡេងដើមខ្លាំង + Auto-Duck (ពេលខ្មែរនិយាយបាត់សំឡេងដើម)": "duck",
    "🎵 លាយសំឡេងដើមធម្មតា (តាមកម្រិត Slider)": "normal",
}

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
    "gemini-2.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "Custom (បញ្ចូលឈ្មោះម៉ូដែលផ្ទាល់)",
]

FALLBACK_MODEL_CHAIN = [
    "gemini-2.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]

GEMINI_TTS_MODELS = [
    "gemini-2.5-flash-preview-tts",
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
# 4. Built-in FFmpeg, Chunked Gemini & TTS Engine
# ==========================================
def check_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def run_cmd(cmd: List[str]) -> Tuple[int, str, str]:
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, proc.stdout, proc.stderr


def get_media_duration(file_path: str) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        file_path,
    ]
    code, out, _ = run_cmd(cmd)
    if code == 0 and out.strip():
        try:
            return max(0.0, float(out.strip()))
        except ValueError:
            pass
    return 0.0


def has_audio_stream(file_path: str) -> bool:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "a",
        "-show_entries", "stream=codec_type",
        "-of", "csv=p=0",
        file_path,
    ]
    code, out, _ = run_cmd(cmd)
    return code == 0 and bool(out.strip())


def split_media_into_chunks(
    video_path: str,
    work_dir: str,
    total_duration: float,
    chunk_sec: int = 45,
    include_video: bool = False,
) -> List[Dict]:
    """
    Split video/audio into short chunks (default 45s) so Gemini translates 100% of every
    single dialogue line from 0:00 to the very end without skipping or stopping early.
    """
    chunks = []
    if total_duration <= 0:
        total_duration = 60.0

    # If video is short (<= chunk_sec + 10s), process as 1 chunk
    if total_duration <= chunk_sec + 10:
        ranges = [(0.0, total_duration)]
    else:
        ranges = []
        t = 0.0
        while t < total_duration - 0.5:
            end_t = min(total_duration, t + chunk_sec)
            # Avoid tiny trailing chunk (< 8s) by merging it into the previous chunk
            if total_duration - end_t < 8.0 and end_t < total_duration:
                end_t = total_duration
            ranges.append((t, end_t))
            t = end_t

    for idx, (c_start, c_end) in enumerate(ranges):
        c_dur = max(0.5, c_end - c_start)
        if include_video:
            out_path = os.path.join(work_dir, f"chunk_{idx:03d}.mp4")
            cmd = [
                "ffmpeg", "-y",
                "-ss", f"{c_start:.2f}",
                "-i", video_path,
                "-t", f"{c_dur:.2f}",
                "-vf", "scale=-2:360",
                "-r", "2",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "32",
                "-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "48k",
                out_path,
            ]
            code, _, _ = run_cmd(cmd)
            if code == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                chunks.append({
                    "index": idx,
                    "start": c_start,
                    "end": c_end,
                    "duration": c_dur,
                    "path": out_path,
                    "mime": "video/mp4",
                })
                continue

        out_audio = os.path.join(work_dir, f"chunk_{idx:03d}.mp3")
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{c_start:.2f}",
            "-i", video_path,
            "-t", f"{c_dur:.2f}",
            "-vn", "-ac", "1", "-ar", "16000", "-b:a", "64k",
            out_audio,
        ]
        code, _, err = run_cmd(cmd)
        if code != 0 or not os.path.exists(out_audio):
            raise RuntimeError(f"មិនអាចកាត់សំឡេងវគ្គទី {idx + 1} បានទេ៖ {err[-300:]}")
        chunks.append({
            "index": idx,
            "start": c_start,
            "end": c_end,
            "duration": c_dur,
            "path": out_audio,
            "mime": "audio/mp3",
        })

    return chunks


def parse_api_keys(raw_text: str) -> List[str]:
    keys = []
    for part in re.split(r"[\n,;]+", raw_text or ""):
        k = part.strip()
        if k and k not in keys:
            keys.append(k)
    return keys


def check_api_key_health(api_key: str, model_name: str = "gemini-2.5-flash") -> Tuple[bool, str]:
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model_name,
            contents="Reply OK",
            config=types.GenerateContentConfig(max_output_tokens=5),
        )
        return True, f"ដំណើរការល្អ ({(resp.text or 'OK').strip()[:20]})"
    except Exception as e:
        msg = str(e)
        return False, (msg[:100] + "...") if len(msg) > 100 else msg


def _is_transient_error(err: Exception) -> bool:
    msg = str(err).upper()
    return any(
        tok in msg
        for tok in ("503", "UNAVAILABLE", "HIGH DEMAND", "OVERLOADED", "429", "RESOURCE_EXHAUSTED", "DEADLINE", "TIMEOUT")
    )


def _build_model_candidates(primary_model: str, chain: List[str]) -> List[str]:
    models = [primary_model]
    for m in chain:
        if m not in models:
            models.append(m)
    return models


def clean_text_for_tts(text: str) -> str:
    """Clean Khmer dialogue so Edge-TTS / Gemini TTS never hits NoAudioReceived."""
    if not text:
        return ""
    s = str(text)
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)|（[^）]*）|【[^】]*】|\{[^}]*\}", " ", s)
    s = re.sub(r"[\u3000-\u303F\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF\uFF00-\uFFEF]+", " ", s)
    s = re.sub(r"[^\u1780-\u17FF0-9A-Za-z\s,\.\?\!\-]", " ", s)
    s = re.sub(r"[\.\?\!\-,]{2,}", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if not re.search(r"[\u1780-\u17D3\u17E0-\u17E9A-Za-z0-9]", s):
        return ""
    return s


def _extract_json_array(raw_text: str) -> List[Dict]:
    """Parse JSON array cleanly, including recovery if Gemini truncated the final item."""
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    # 1. Standard JSON parse
    try:
        data = json.loads(cleaned)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("segments", "dialogue", "lines", "subtitles", "items"):
                if isinstance(data.get(key), list):
                    return data[key]
    except json.JSONDecodeError:
        pass

    # 2. Extract array block
    match = re.search(r"\[.*\]", cleaned, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass

    # 3. Truncated JSON recovery: salvage every complete {...} object
    recovered = []
    for obj_match in re.finditer(r"\{[^{}]*\}", cleaned, re.DOTALL):
        try:
            obj = json.loads(obj_match.group(0))
            if isinstance(obj, dict) and ("khmer" in obj or "start" in obj):
                recovered.append(obj)
        except json.JSONDecodeError:
            continue
    if recovered:
        return recovered

    raise ValueError("Gemini មិនបានបញ្ជូនទិន្នន័យ JSON ត្រឹមត្រូវទេ។ សូមព្យាយាមម្តងទៀត។")


def _normalize_chunk_segments(
    raw_segments: List[Dict],
    chunk_start: float,
    chunk_duration: float,
    video_duration: float,
) -> List[Dict]:
    valid_speakers = set(SPEAKER_PROFILES.keys())
    cleaned = []
    for item in raw_segments:
        if not isinstance(item, dict):
            continue
        khmer_text = clean_text_for_tts(str(item.get("khmer", "")))
        if not khmer_text:
            continue
        try:
            rel_start = max(0.0, float(item.get("start", 0.0)))
            rel_end = float(item.get("end", rel_start + 2.0))
        except (ValueError, TypeError):
            continue

        # Clamp within chunk bounds before applying global offset
        rel_start = min(rel_start, max(0.0, chunk_duration - 0.1))
        rel_end = min(rel_end, chunk_duration)
        if rel_end <= rel_start + 0.12:
            rel_end = min(chunk_duration, rel_start + 1.4)

        abs_start = chunk_start + rel_start
        abs_end = chunk_start + rel_end
        if video_duration > 0:
            abs_start = min(abs_start, max(0.0, video_duration - 0.15))
            abs_end = min(abs_end, video_duration)

        speaker = str(item.get("speaker", "M1")).strip().upper()
        if speaker == "M":
            speaker = "M1"
        elif speaker == "F":
            speaker = "F1"
        elif speaker not in valid_speakers:
            speaker = "M1" if speaker.startswith("M") else ("F1" if speaker.startswith("F") else "N")

        cleaned.append({
            "start": round(abs_start, 2),
            "end": round(abs_end, 2),
            "speaker": speaker,
            "emotion": str(item.get("emotion", "natural")).strip(),
            "original": str(item.get("original", "")).strip(),
            "khmer": khmer_text,
        })

    cleaned.sort(key=lambda x: x["start"])
    return cleaned


def _translate_single_chunk(
    chunk: Dict,
    chunk_num: int,
    total_chunks: int,
    video_duration: float,
    api_keys: List[str],
    model_name: str,
    source_language: str,
    style_instruction: str,
    prev_context: List[Dict],
    status_callback: Optional[Callable[[str], None]] = None,
) -> List[Dict]:
    src_hint = (
        "Auto-detect the spoken language (likely Chinese, English, Thai, Korean, or Japanese)."
        if source_language.startswith("ស្វែងរក")
        else f"The spoken language is {source_language}."
    )

    context_block = ""
    if prev_context:
        ctx_lines = "\n".join(
            [f"- [{c['speaker']}] {c.get('original', '')} => {c['khmer']}" for c in prev_context[-3:]]
        )
        context_block = (
            "\nPrevious dialogue context (ONLY for keeping speaker IDs M1/M2/F1/F2 consistent; DO NOT re-translate these):\n"
            f"{ctx_lines}\n"
        )

    prompt = f"""You are an expert Khmer drama dubbing director and script translator.
This is media part {chunk_num}/{total_chunks} with exact duration {chunk['duration']:.2f} seconds (from 0.00s to {chunk['duration']:.2f}s).
{src_hint}
{context_block}
Style Guideline:
{style_instruction}

CRITICAL RULES FOR 100% COMPLETE TRANSLATION:
1. Transcribe and translate EVERY SINGLE SPOKEN LINE from 0.00s ALL THE WAY to {chunk['duration']:.2f}s.
   - NEVER stop early! NEVER skip short exclamations, fast arguments, whispers, or lines near the end of the clip!
   - Timestamps (`start`, `end`) MUST be relative to THIS clip (between 0.00 and {chunk['duration']:.2f}).
2. Assign consistent speaker tags throughout the drama using ONLY:
   - "M1" (main male), "M2" (2nd male/deeper), "M3" (3rd male/younger)
   - "F1" (main female), "F2" (2nd female/sharp), "F3" (3rd female/older)
   - "N" (narrator)
3. Translate into PURE, natural spoken Khmer for voice acting:
   - In "khmer", write ONLY speakable Khmer words. NO Chinese characters, NO English words, NO emojis, NO stage directions like (សើច) or [យំ].
   - Keep Khmer phrasing concise so it finishes cleanly within the timestamp.
4. If this specific part has NO speech at all (only music/silence), return an empty JSON array `[]`.
5. Return ONLY a valid JSON array with exact keys:
   `start` (float), `end` (float), `speaker` (string), `emotion` (string), `original` (string), `khmer` (string).
"""

    candidate_models = _build_model_candidates(model_name, FALLBACK_MODEL_CHAIN)
    last_error = None

    for idx, api_key in enumerate(api_keys):
        client = genai.Client(api_key=api_key)
        uploaded_file = None
        try:
            if status_callback:
                m_start = f"{int(chunk['start'] // 60)}:{int(chunk['start'] % 60):02d}"
                m_end = f"{int(chunk['end'] // 60)}:{int(chunk['end'] % 60):02d}"
                status_callback(f"☁️ វគ្គ {chunk_num}/{total_chunks} ({m_start} → {m_end})៖ កំពុងបញ្ជូនទៅ Gemini...")

            uploaded_file = client.files.upload(file=chunk["path"], config={"mime_type": chunk["mime"]})

            wait_tries = 0
            while getattr(uploaded_file.state, "name", str(uploaded_file.state)) == "PROCESSING" and wait_tries < 60:
                time.sleep(2)
                uploaded_file = client.files.get(name=uploaded_file.name)
                wait_tries += 1

            state_name = getattr(uploaded_file.state, "name", str(uploaded_file.state))
            if state_name == "FAILED":
                raise RuntimeError("Gemini File processing failed.")

            for m_idx, cur_model in enumerate(candidate_models):
                max_attempts = 2 if m_idx == 0 else 1
                for attempt in range(max_attempts):
                    try:
                        if status_callback:
                            retry_txt = f" (សាកម្តងទៀត)" if attempt > 0 else ""
                            status_callback(
                                f"🧠 វគ្គ {chunk_num}/{total_chunks} — Gemini (`{cur_model}`){retry_txt} កំពុងបកប្រែគ្រប់ប្រយោគ..."
                            )

                        response = client.models.generate_content(
                            model=cur_model,
                            contents=[uploaded_file, prompt],
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                temperature=0.3,
                                max_output_tokens=8192,
                            ),
                        )

                        raw_items = _extract_json_array(response.text)
                        return _normalize_chunk_segments(
                            raw_items,
                            chunk_start=chunk["start"],
                            chunk_duration=chunk["duration"],
                            video_duration=video_duration,
                        )

                    except Exception as e:
                        last_error = e
                        if _is_transient_error(e):
                            if attempt < max_attempts - 1:
                                if status_callback:
                                    status_callback(f"⏳ `{cur_model}` ជាប់រវល់ (503) — រង់ចាំ 3 វិនាទី...")
                                time.sleep(3)
                                continue
                            elif m_idx < len(candidate_models) - 1:
                                next_m = candidate_models[m_idx + 1]
                                if status_callback:
                                    status_callback(f"🔄 ប្តូរទៅ `{next_m}` ដោយស្វ័យប្រវត្តិ...")
                                time.sleep(1.2)
                                break
                        elif "404" in str(e) or "NOT_FOUND" in str(e).upper():
                            if m_idx < len(candidate_models) - 1:
                                break
                            raise
                        else:
                            raise

        except Exception as e:
            last_error = e
            if status_callback and idx < len(api_keys) - 1:
                status_callback(f"⚠️ Key #{idx + 1} មានបញ្ហា កំពុងប្តូរទៅ Key #{idx + 2}...")
        finally:
            if uploaded_file is not None:
                try:
                    client.files.delete(name=uploaded_file.name)
                except Exception:
                    pass

    raise RuntimeError(f"វគ្គទី {chunk_num}/{total_chunks} បកប្រែបរាជ័យ៖ {last_error}")


def analyze_and_translate_drama_full(
    video_path: str,
    work_dir: str,
    video_duration: float,
    api_keys: List[str],
    model_name: str,
    source_language: str,
    style_instruction: str,
    chunk_sec: int = 45,
    include_video: bool = False,
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> List[Dict]:
    """Slice media into 45s chunks and translate 100% of the episode cleanly."""
    if progress_callback:
        progress_callback(0.05, "✂️ កំពុងកាត់សំឡេងជាវគ្គខ្លីៗ (45 វិនាទី/វគ្គ) ដើម្បីបកប្រែឱ្យអស់ ១០០%...")

    chunks = split_media_into_chunks(
        video_path=video_path,
        work_dir=work_dir,
        total_duration=video_duration,
        chunk_sec=chunk_sec,
        include_video=include_video,
    )

    all_segments: List[Dict] = []
    total_chunks = len(chunks)

    for c_idx, chunk in enumerate(chunks, start=1):
        def _chunk_status(msg: str):
            if progress_callback:
                frac = 0.08 + ((c_idx - 0.5) / max(total_chunks, 1)) * 0.37
                progress_callback(frac, msg)

        chunk_segs = _translate_single_chunk(
            chunk=chunk,
            chunk_num=c_idx,
            total_chunks=total_chunks,
            video_duration=video_duration,
            api_keys=api_keys,
            model_name=model_name,
            source_language=source_language,
            style_instruction=style_instruction,
            prev_context=all_segments[-3:],
            status_callback=_chunk_status,
        )
        all_segments.extend(chunk_segs)

        # Free chunk file immediately to save disk/RAM
        if os.path.exists(chunk["path"]):
            try:
                os.remove(chunk["path"])
            except OSError:
                pass

        if progress_callback:
            frac = 0.08 + (c_idx / max(total_chunks, 1)) * 0.37
            progress_callback(frac, f"✅ បកប្រែរួចវគ្គ {c_idx}/{total_chunks} (សរុប {len(all_segments)} ប្រយោគ)")

    all_segments.sort(key=lambda x: x["start"])
    if not all_segments:
        raise ValueError("រកមិនឃើញប្រយោគសន្ទនានៅក្នុងវីដេអូនេះទេ។")
    return all_segments


def save_audio_bytes_as_wav(raw_bytes: bytes, out_wav: str, sample_rate: int = 24000) -> None:
    if raw_bytes[:4] == b"RIFF":
        with open(out_wav, "wb") as f:
            f.write(raw_bytes)
    else:
        with wave.open(out_wav, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(raw_bytes)


def synthesize_line_gemini_tts(
    text: str,
    speaker: str,
    out_wav: str,
    api_key: str,
    tts_model: str = "gemini-2.5-flash-preview-tts",
) -> None:
    profile = SPEAKER_PROFILES.get(speaker, SPEAKER_PROFILES["M1"])
    voice_name = profile["gemini_voice"]
    client = genai.Client(api_key=api_key)

    tts_candidates = _build_model_candidates(tts_model, GEMINI_TTS_MODELS)
    last_err = None

    for cur_tts_model in tts_candidates:
        try:
            response = client.models.generate_content(
                model=cur_tts_model,
                contents=text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                        )
                    ),
                ),
            )
            audio_bytes = None
            if response.candidates:
                for part in response.candidates[0].content.parts:
                    if getattr(part, "inline_data", None) and part.inline_data.data:
                        data = part.inline_data.data
                        audio_bytes = base64.b64decode(data) if isinstance(data, str) else data
                        break

            if audio_bytes and len(audio_bytes) > 100:
                save_audio_bytes_as_wav(audio_bytes, out_wav)
                return
            last_err = RuntimeError(f"{cur_tts_model} មិនបានបញ្ជូនសំឡេងមកវិញទេ។")
        except Exception as e:
            last_err = e
            continue

    raise RuntimeError(f"Gemini TTS បរាជ័យ៖ {last_err}")


def _run_async_coro(coro):
    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(coro)
    finally:
        loop.close()


async def _edge_tts_save(text: str, voice: str, out_mp3: str) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(out_mp3)


def synthesize_line_edge_tts(text: str, speaker: str, out_wav: str) -> None:
    profile = SPEAKER_PROFILES.get(speaker, SPEAKER_PROFILES["M1"])
    voice = profile["edge_voice"]
    pitch_factor = float(profile.get("pitch_factor", 1.0))
    tmp_mp3 = out_wav + ".mp3"

    last_err = None
    for attempt in range(2):
        try:
            if os.path.exists(tmp_mp3):
                os.remove(tmp_mp3)
            _run_async_coro(_edge_tts_save(text=text, voice=voice, out_mp3=tmp_mp3))
            if os.path.exists(tmp_mp3) and os.path.getsize(tmp_mp3) > 128:
                last_err = None
                break
            last_err = RuntimeError("Edge-TTS returned empty audio.")
        except Exception as e:
            last_err = e
            if attempt == 0:
                time.sleep(0.6)

    if last_err is not None:
        if os.path.exists(tmp_mp3):
            os.remove(tmp_mp3)
        raise last_err

    filters = ["aresample=44100"]
    if abs(pitch_factor - 1.0) > 0.01:
        shifted_rate = int(round(44100 * pitch_factor))
        inv_tempo = 1.0 / pitch_factor
        filters.append(f"asetrate={shifted_rate}")
        filters.append("aresample=44100")
        filters.append(f"atempo={inv_tempo:.3f}")
    filters.append("silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB")

    cmd = [
        "ffmpeg", "-y", "-i", tmp_mp3,
        "-af", ",".join(filters),
        "-ar", "44100", "-ac", "2",
        out_wav,
    ]
    code, _, err = run_cmd(cmd)
    if os.path.exists(tmp_mp3):
        os.remove(tmp_mp3)
    if code != 0 or not os.path.exists(out_wav):
        raise RuntimeError(f"បំប្លែងសំឡេង Edge-TTS បរាជ័យ៖ {err[-200:]}")


def normalize_and_fit_segment(raw_wav: str, fitted_wav: str, max_slot_sec: float, max_speed: float = 1.45) -> None:
    seg_dur = get_media_duration(raw_wav)
    filters = ["silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB"]

    if seg_dur > 0.2 and max_slot_sec > 0.35 and seg_dur > max_slot_sec:
        ratio = min(max_speed, max(1.0, seg_dur / max_slot_sec))
        if ratio > 1.03:
            filters.append(f"atempo={ratio:.3f}")

    cmd = [
        "ffmpeg", "-y", "-i", raw_wav,
        "-af", ",".join(filters),
        "-ar", "44100", "-ac", "2",
        fitted_wav,
    ]
    code, _, _ = run_cmd(cmd)
    if code != 0 or not os.path.exists(fitted_wav):
        shutil.copyfile(raw_wav, fitted_wav)


def synthesize_all_segments(
    segments: List[Dict],
    work_dir: str,
    voice_engine: str,
    api_keys: List[str],
    video_duration: float,
    tts_model: str = "gemini-2.5-flash-preview-tts",
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> Tuple[List[Dict], int]:
    dub_clips = []
    fallback_count = 0
    edge_consecutive_fails = 0
    total = len(segments)
    key_idx = 0
    last_tts_error = None

    for i, seg in enumerate(segments):
        text = clean_text_for_tts(seg.get("khmer", ""))
        if not text:
            continue

        speaker = seg.get("speaker", "M1")
        start = float(seg["start"])
        end = float(seg["end"])

        if i + 1 < total:
            next_start = float(segments[i + 1]["start"])
            max_slot = max(end - start, next_start - start - 0.06)
        else:
            max_slot = max(end - start, (video_duration - start) if video_duration > start else 4.0)

        raw_wav = os.path.join(work_dir, f"seg_{i:04d}_raw.wav")
        fit_wav = os.path.join(work_dir, f"seg_{i:04d}_fit.wav")

        if progress_callback:
            progress_callback(
                (i + 1) / max(total, 1),
                f"🎙️ កំពុងបង្កើតសំឡេង AI ({i + 1}/{total}) — [{speaker}] {text[:28]}...",
            )

        def _try_gemini() -> bool:
            nonlocal key_idx, last_tts_error
            if not api_keys:
                return False
            for attempt in range(len(api_keys)):
                cur_key = api_keys[(key_idx + attempt) % len(api_keys)]
                try:
                    synthesize_line_gemini_tts(
                        text=text,
                        speaker=speaker,
                        out_wav=raw_wav,
                        api_key=cur_key,
                        tts_model=tts_model,
                    )
                    key_idx = (key_idx + attempt + 1) % len(api_keys)
                    return True
                except Exception as e:
                    last_tts_error = e
            return False

        def _try_edge() -> bool:
            nonlocal last_tts_error
            try:
                synthesize_line_edge_tts(text=text, speaker=speaker, out_wav=raw_wav)
                return True
            except Exception as e:
                last_tts_error = e
                return False

        synthesized = False
        if voice_engine == "gemini" or edge_consecutive_fails >= 2:
            synthesized = _try_gemini()
            if not synthesized and edge_consecutive_fails < 2:
                fallback_count += 1
                synthesized = _try_edge()
        else:
            synthesized = _try_edge()
            if synthesized:
                edge_consecutive_fails = 0
            else:
                edge_consecutive_fails += 1
                if progress_callback:
                    progress_callback(
                        (i + 1) / max(total, 1),
                        f"🔄 Edge-TTS ជាប់រវល់នៅប្រយោគ #{i + 1} — ប្តូរទៅ Gemini AI Voice ស្វ័យប្រវត្តិ...",
                    )
                fallback_count += 1
                synthesized = _try_gemini()

        if not synthesized or not os.path.exists(raw_wav):
            continue

        normalize_and_fit_segment(raw_wav, fit_wav, max_slot_sec=max_slot)
        if os.path.exists(raw_wav):
            os.remove(raw_wav)

        dub_clips.append({"path": fit_wav, "start": start})

    if not dub_clips:
        raise RuntimeError(f"មិនអាចបង្កើតសំឡេង AI បានទេ៖ {last_tts_error}")

    return dub_clips, fallback_count


def _mix_batch_to_wav(clips: List[Dict], out_wav: str) -> None:
    cmd = ["ffmpeg", "-y"]
    filter_parts = []
    mix_labels = []

    for idx, clip in enumerate(clips):
        cmd.extend(["-i", clip["path"]])
        delay_ms = max(0, int(round(clip["start"] * 1000)))
        label = f"a{idx}"
        filter_parts.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms}[{label}]")
        mix_labels.append(f"[{label}]")

    if len(clips) == 1:
        filter_complex = filter_parts[0]
        final_map = "[a0]"
    else:
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(clips)}:duration=longest:dropout_transition=0:normalize=0[mixed]"
        )
        filter_complex = ";".join(filter_parts)
        final_map = "[mixed]"

    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", final_map,
        "-ar", "44100", "-ac", "2",
        out_wav,
    ])
    code, _, err = run_cmd(cmd)
    if code != 0 or not os.path.exists(out_wav):
        raise RuntimeError(f"FFmpeg លាយសំឡេងបរាជ័យ៖ {err[-300:]}")


def render_dubbed_video(
    video_path: str,
    dub_clips: List[Dict],
    output_mp4: str,
    work_dir: str,
    video_duration: float,
    mix_mode: str = "duck",
    bgm_volume: float = 0.05,
    voice_volume: float = 1.50,
    status_callback: Optional[Callable[[str], None]] = None,
) -> str:
    """
    Mix timed Khmer AI voices with original video audio:
    - 'mute': 0% original sound (100% pure Khmer AI voice)
    - 'duck': Heavy original reduction + lowpass + automatic sidechain ducking whenever Khmer speaks
    - 'normal': Standard volume mix
    """
    if not dub_clips:
        raise ValueError("មិនមានឯកសារសំឡេងសម្រាប់បញ្ចូលក្នុងវីដេអូទេ។")

    if status_callback:
        status_callback("🎛️ កំពុងតម្រៀប និងលាយសំឡេង AI តាមវិនាទីជាក់លាក់...")

    batch_size = 20
    batch_files = []
    for b_idx in range(0, len(dub_clips), batch_size):
        chunk = dub_clips[b_idx:b_idx + batch_size]
        batch_wav = os.path.join(work_dir, f"batch_{b_idx // batch_size}.wav")
        _mix_batch_to_wav(chunk, batch_wav)
        batch_files.append(batch_wav)

    voice_track = os.path.join(work_dir, "full_khmer_voice.wav")
    if len(batch_files) == 1:
        voice_track = batch_files[0]
    else:
        cmd = ["ffmpeg", "-y"]
        labels = []
        for idx, bf in enumerate(batch_files):
            cmd.extend(["-i", bf])
            labels.append(f"[{idx}:a]")
        cmd.extend([
            "-filter_complex",
            f"{''.join(labels)}amix=inputs={len(batch_files)}:duration=longest:dropout_transition=0:normalize=0[vout]",
            "-map", "[vout]",
            "-ar", "44100", "-ac", "2",
            voice_track,
        ])
        code, _, err = run_cmd(cmd)
        if code != 0:
            raise RuntimeError(f"មិនអាចរួមបញ្ចូលសំឡេងបានទេ៖ {err[-300:]}")

    if status_callback:
        status_callback("🎬 កំពុងបញ្ចូលសំឡេងខ្មែរ និងសម្រួលសំឡេងដើម (Render MP4)...")

    vid_has_audio = has_audio_stream(video_path)
    safe_dur = max(video_duration, get_media_duration(voice_track), 1.0)

    def _build_render_cmd(filter_complex: str, vcodec: str = "copy") -> List[str]:
        cmd_out = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", voice_track,
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", vcodec,
        ]
        if vcodec != "copy":
            cmd_out.extend(["-preset", "veryfast"])
        cmd_out.extend([
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            output_mp4,
        ])
        return cmd_out

    # Build primary filtergraph based on selected mix_mode
    if not vid_has_audio or mix_mode == "mute" or bgm_volume <= 0.005:
        primary_filter = (
            f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"dynaudnorm=f=150:g=15,volume={voice_volume:.2f},"
            f"apad=whole_dur={safe_dur:.2f},atrim=0:{safe_dur:.2f},"
            f"alimiter=limit=0.95[aout]"
        )
        simple_filter = (
            f"[1:a]volume={voice_volume:.2f},apad=whole_dur={safe_dur:.2f},atrim=0:{safe_dur:.2f},"
            f"alimiter=limit=0.95[aout]"
        )
    elif mix_mode == "duck":
        # Heavy reduction + lowpass (muffles harsh original speech) + sidechain ducking when Khmer speaks
        primary_filter = (
            f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo,lowpass=f=2600,volume={bgm_volume:.3f}[bgm_raw];"
            f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,dynaudnorm=f=150:g=15,volume={voice_volume:.2f},"
            f"apad=whole_dur={safe_dur:.2f},atrim=0:{safe_dur:.2f},asplit=2[vox_main][vox_sc];"
            f"[bgm_raw][vox_sc]sidechaincompress=threshold=0.012:ratio=14:attack=20:release=260[bgm_ducked];"
            f"[bgm_ducked][vox_main]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95[aout]"
        )
        simple_filter = (
            f"[0:a]volume={bgm_volume * 0.5:.3f}[bgm];"
            f"[1:a]volume={voice_volume:.2f},apad=whole_dur={safe_dur:.2f},atrim=0:{safe_dur:.2f}[vox];"
            f"[bgm][vox]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
        )
    else:
        primary_filter = (
            f"[0:a]volume={bgm_volume:.3f}[bgm];"
            f"[1:a]dynaudnorm=f=150:g=15,volume={voice_volume:.2f},apad=whole_dur={safe_dur:.2f},atrim=0:{safe_dur:.2f}[vox];"
            f"[bgm][vox]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
        )
        simple_filter = (
            f"[0:a]volume={bgm_volume:.3f}[bgm];"
            f"[1:a]volume={voice_volume:.2f},apad=whole_dur={safe_dur:.2f},atrim=0:{safe_dur:.2f}[vox];"
            f"[bgm][vox]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
        )

    # Attempt 1: Primary filter + fast stream-copy video
    code, _, err = run_cmd(_build_render_cmd(primary_filter, "copy"))
    if code == 0 and os.path.exists(output_mp4):
        return output_mp4

    # Attempt 2: Simple fallback filter + fast stream-copy video
    code2, _, err2 = run_cmd(_build_render_cmd(simple_filter, "copy"))
    if code2 == 0 and os.path.exists(output_mp4):
        return output_mp4

    # Attempt 3: Re-encode video (for WebM/VP9 inputs) + simple filter
    code3, _, err3 = run_cmd(_build_render_cmd(simple_filter, "libx264"))
    if code3 == 0 and os.path.exists(output_mp4):
        return output_mp4

    raise RuntimeError(f"Render វីដេអូបរាជ័យ៖ {err3[-300:]}")


def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def generate_srt(segments: List[Dict], include_speaker: bool = False) -> str:
    lines = []
    for idx, seg in enumerate(segments, start=1):
        start_s = _fmt_srt_time(float(seg["start"]))
        end_s = _fmt_srt_time(float(seg["end"]))
        text = seg["khmer"].strip()
        if include_speaker:
            text = f"[{seg.get('speaker', 'M1')}] {text}"
        lines.append(f"{idx}\n{start_s} --> {end_s}\n{text}\n")
    return "\n".join(lines)


# ==========================================
# 5. State, Secrets & Theme CSS
# ==========================================
def get_secret_keys() -> str:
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


def set_theme_callback(new_theme: str):
    st.session_state.theme_name = new_theme


def apply_theme_css(theme: dict):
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

            .block-container {{
                padding-top: 3.1rem !important;
                padding-bottom: 3.5rem !important;
                padding-left: 1rem !important;
                padding-right: 1rem !important;
                max-width: 780px;
            }}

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

            .glass-card {{
                background: {theme["card_bg"]};
                border: 1px solid {theme["card_border"]};
                border-radius: 14px;
                padding: 1rem 1.1rem;
                margin-bottom: 0.9rem;
            }}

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

            label, .stMarkdown p, .stRadio label {{
                color: {theme["text_main"]} !important;
            }}

            .stProgress > div > div > div > div {{
                background: linear-gradient(90deg, {theme["accent"]}, {theme["accent_2"]}) !important;
            }}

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


# ==========================================
# 6. Initialize & Sidebar Controls
# ==========================================
init_state()
secret_keys_str = get_secret_keys()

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
        model_name = st.text_input("Model ID", value="gemini-2.5-flash").strip()
    else:
        model_name = selected_model_opt

    if active_keys and st.button("🩺 ពិនិត្យសុខភាព API Keys", use_container_width=True):
        for idx, k in enumerate(active_keys, start=1):
            ok, msg = check_api_key_health(k, model_name="gemini-2.5-flash")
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
            "⚡ Edge-TTS ឥតគិតថ្លៃ (ប្តូរទៅ Gemini Voice ស្វ័យប្រវត្តិបើជាប់)",
            "🌟 Gemini AI Voice (សំឡេងធម្មជាតិ មានមនោសញ្ចេតនា)",
        ],
        index=0,
    )
    voice_engine = "gemini" if voice_engine_choice.startswith("🌟") else "edge"

    tts_model_name = st.selectbox("ម៉ូដែលសំឡេង Gemini TTS (បម្រុង/ផ្ទាល់)", GEMINI_TTS_MODELS, index=0)

    st.divider()
    chunk_sec = st.slider(
        "✂️ កាត់វគ្គបកប្រែ (វិនាទី/វគ្គ)",
        min_value=30,
        max_value=90,
        value=45,
        step=5,
        help="កាត់ខ្លី (40-45 វិនាទី) ជួយឱ្យ Gemini បកប្រែបានអស់ ១០០% មិនរំលងប្រយោគ និងមិនដាច់ពាក់កណ្តាល។",
    )
    st.caption("⚡ All-in-One v3.0 (100% Chunked + Auto-Duck)")

apply_theme_css(THEMES[st.session_state.theme_name])

# ==========================================
# 7. Main Header & Theme Quick-Switch
# ==========================================
st.markdown(
    """
    <div class="hero-box">
        <h1>🎬 បកប្រែរឿងនិយាយខ្មែរ AI</h1>
        <p>បកប្រែរឿងឱ្យអស់ ១០០% បំបែកតួប្រុស-ស្រី បន្ថយសំឡេងដើមស្វ័យប្រវត្តិ & ជីមីណាយឆាត (v3.0)</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.expander("🎨 ប្តូរពណ៌ផ្ទៃកម្មវិធី (ចុចជ្រើសពណ៌ផ្សេង)", expanded=False):
    cols_t = st.columns(2)
    for idx, t_name in enumerate(THEMES.keys()):
        with cols_t[idx % 2]:
            btn_type = "primary" if st.session_state.theme_name == t_name else "secondary"
            st.button(
                t_name,
                key=f"quick_theme_{idx}",
                type=btn_type,
                on_click=set_theme_callback,
                args=(t_name,),
                use_container_width=True,
            )

if not check_ffmpeg():
    st.error("❌ **រកមិនឃើញ `ffmpeg`!** — សូមប្រាកដថាមានឯកសារ `packages.txt` (មានពាក្យ `ffmpeg`) លើ GitHub។")

if not active_keys:
    st.info("🔑 **សូមបញ្ចូល Gemini API Key ជាមុនសិន** — ចុចសញ្ញា **>>** នៅជ្រុងខាងលើឆ្វេង ដើម្បីបើក Sidebar ហើយបិទភ្ជាប់ Key (ឬដាក់ក្នុង Streamlit Secrets)។")

# ==========================================
# 8. Main Tabs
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

    # Clear Audio Mode Control (fixes loud original audio!)
    selected_mix_label = st.selectbox(
        "🎚️ របៀបគ្រប់គ្រងសំឡេងរឿងដើម (កុំឱ្យលឺសំឡេងចិនលាយ)",
        options=list(AUDIO_MIX_MODES.keys()),
        index=1,
    )
    mix_mode = AUDIO_MIX_MODES[selected_mix_label]

    col3, col4 = st.columns(2)
    with col3:
        if mix_mode == "mute":
            bgm_vol = 0.0
            st.slider("🎵 សំឡេងរឿងដើម (បិទ 0%)", 0, 35, 0, disabled=True)
        else:
            bgm_vol = st.slider("🎵 សំឡេងរឿងដើម (BGM %)", 0, 35, 5, step=1) / 100.0
    with col4:
        voice_vol = st.slider("🔊 កម្រិតសំឡេងបញ្ចូលខ្មែរ (%)", 100, 220, 150, step=10) / 100.0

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

                def _on_trans_progress(frac: float, msg: str):
                    status_box.info(msg)
                    prog_bar.progress(min(0.45, max(0.0, frac)))

                segments = analyze_and_translate_drama_full(
                    video_path=input_video_path,
                    work_dir=work_dir,
                    video_duration=vid_dur,
                    api_keys=active_keys,
                    model_name=model_name,
                    source_language=source_lang,
                    style_instruction=DRAMA_STYLES[selected_style],
                    chunk_sec=chunk_sec,
                    include_video=use_video_vision,
                    progress_callback=_on_trans_progress,
                )
                st.session_state.segments = segments
                prog_bar.progress(0.45)

                if run_script_only:
                    prog_bar.progress(1.0)
                    last_t = segments[-1]["end"] if segments else 0.0
                    status_box.success(
                        f"✅ បកប្រែស្គ្រីបរួចរាល់ចំនួន **{len(segments)} ប្រយោគ** (ដល់វិនាទី {last_t:.1f}s / {vid_dur:.1f}s)! ចូលទៅផ្ទាំង **'📝 កែស្គ្រីប & ដូរតួ'**។"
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
                        video_duration=vid_dur,
                        mix_mode=mix_mode,
                        bgm_volume=bgm_vol,
                        voice_volume=voice_vol,
                        status_callback=lambda m: status_box.info(m),
                    )

                    with open(out_mp4, "rb") as f:
                        st.session_state.dubbed_video_bytes = f.read()
                    st.session_state.dubbed_video_name = f"{base_name}_KhmerAI.mp4"

                    prog_bar.progress(1.0)
                    last_t = segments[-1]["end"] if segments else 0.0
                    extra_note = f" (ប្តូរសំឡេងបម្រុង {fb_count} ដង)" if fb_count > 0 else ""
                    status_box.success(
                        f"🎉 រួចរាល់ ១០០%! បកប្រែបាន {len(dub_clips)}/{len(segments)} ប្រយោគ (ដល់ {last_t:.1f}s / {vid_dur:.1f}s){extra_note}"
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
        st.caption("កែពាក្យខ្មែរ ឬប្តូរតួអង្គ រួចចុចបង្កើតសំឡេងឡើងវិញ (ប្រើការកំណត់សំឡេងដើមពីផ្ទាំងទី ១) ដោយមិនបាច់បកប្រែម្តងទៀត!")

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
                        video_duration=st.session_state.video_duration,
                        mix_mode=mix_mode,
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
