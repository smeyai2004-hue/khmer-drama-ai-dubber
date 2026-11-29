import os
import re
import io
import json
import wave
import time
import base64
import shutil
import asyncio
import tempfile
import subprocess
from typing import List, Dict, Tuple, Optional, Callable

import edge_tts
from google import genai
from google.genai import types


# ==========================================
# Character Voice Profiles (Multi-Character)
# Pitch shift is handled cleanly by FFmpeg so Edge-TTS never rejects SSML.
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

# Automatic fallback chain when a translation model hits 503 UNAVAILABLE or 429
FALLBACK_MODEL_CHAIN = [
    "gemini-2.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]

# Automatic fallback chain for Gemini TTS
FALLBACK_TTS_MODELS = [
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-2.5-flash-preview-tts",
]


# ==========================================
# FFmpeg & Media Utilities
# ==========================================
def check_ffmpeg() -> bool:
    """Return True if both ffmpeg and ffprobe are available on PATH."""
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def run_cmd(cmd: List[str]) -> Tuple[int, str, str]:
    """Execute a subprocess safely and return (returncode, stdout, stderr)."""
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
    """Return media duration in seconds using ffprobe."""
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
    """Check whether the video file contains an audio stream."""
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


def prepare_media_for_gemini(video_path: str, work_dir: str, include_video: bool = False) -> Tuple[str, str]:
    """
    Extract lightweight audio (or compressed 360p video) to upload quickly to Gemini
    without consuming heavy RAM or bandwidth on Streamlit Cloud.
    Returns (file_path, mime_type).
    """
    if include_video:
        out_path = os.path.join(work_dir, "gemini_input_360p.mp4")
        cmd = [
            "ffmpeg", "-y", "-i", video_path,
            "-vf", "scale=-2:360",
            "-r", "2",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "32",
            "-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "48k",
            out_path,
        ]
        code, _, err = run_cmd(cmd)
        if code == 0 and os.path.exists(out_path):
            return out_path, "video/mp4"

    out_audio = os.path.join(work_dir, "gemini_input_audio.mp3")
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k",
        out_audio,
    ]
    code, _, err = run_cmd(cmd)
    if code != 0 or not os.path.exists(out_audio):
        raise RuntimeError(f"មិនអាចដកសំឡេងចេញពីវីដេអូបានទេ៖ {err[-300:]}")
    return out_audio, "audio/mp3"


# ==========================================
# Multi-Key Gemini Helper & Health Check
# ==========================================
def parse_api_keys(raw_text: str) -> List[str]:
    """Parse one or more Gemini API keys separated by newlines or commas."""
    keys = []
    for part in re.split(r"[\n,;]+", raw_text or ""):
        k = part.strip()
        if k and k not in keys:
            keys.append(k)
    return keys


def check_api_key_health(api_key: str, model_name: str = "gemini-2.5-flash") -> Tuple[bool, str]:
    """Test if a Gemini API key is valid and active."""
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
        if len(msg) > 100:
            msg = msg[:100] + "..."
        return False, msg


def _is_transient_error(err: Exception) -> bool:
    """Detect 503 UNAVAILABLE, high demand, 429 rate limit, or timeout errors."""
    msg = str(err).upper()
    return any(tok in msg for tok in ("503", "UNAVAILABLE", "HIGH DEMAND", "OVERLOADED", "429", "RESOURCE_EXHAUSTED", "DEADLINE", "TIMEOUT"))


def _build_model_candidates(primary_model: str, chain: List[str]) -> List[str]:
    """Build ordered list starting with user's chosen model followed by fallback models."""
    models = [primary_model]
    for m in chain:
        if m not in models:
            models.append(m)
    return models


# ==========================================
# Text Cleaning for Khmer TTS (Fixes Edge-TTS NoAudioReceived)
# ==========================================
def clean_text_for_tts(text: str) -> str:
    """
    Sanitize translated Khmer dialogue so Edge-TTS / Gemini TTS never fails with
    'NoAudioReceived' due to stage directions, emojis, Chinese chars, or stray symbols.
    """
    if not text:
        return ""
    s = str(text)
    # Remove bracketed sound effects / stage directions e.g. (សើច), [យំ], 【...】
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)|（[^）]*）|【[^】]*】|\{[^}]*\}", " ", s)
    # Remove CJK / Chinese / Japanese / Korean characters if any leaked into Khmer text
    s = re.sub(r"[\u3000-\u303F\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF\uFF00-\uFFEF]+", " ", s)
    # Keep Khmer script (U+1780-U+17FF), Latin letters/digits, spaces, and basic safe punctuation
    s = re.sub(r"[^\u1780-\u17FF0-9A-Za-z\s,\.\?\!\-]", " ", s)
    # Collapse repeated punctuation and whitespace
    s = re.sub(r"[\.\?\!\-,]{2,}", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # Must contain at least one Khmer letter or alphanumeric character to be speakable
    if not re.search(r"[\u1780-\u17D3\u17E0-\u17E9A-Za-z0-9]", s):
        return ""
    return s


# ==========================================
# Gemini Drama Transcription & Khmer Translation
# ==========================================
def _extract_json_array(raw_text: str) -> List[Dict]:
    """Safely parse JSON array from Gemini output even if wrapped in code fences."""
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        data = json.loads(cleaned)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("segments", "dialogue", "lines", "subtitles", "items"):
                if isinstance(data.get(key), list):
                    return data[key]
    except json.JSONDecodeError:
        match = re.search(r"\[.*\]", cleaned, re.DOTALL)
        if match:
            data = json.loads(match.group(0))
            if isinstance(data, list):
                return data
    raise ValueError("Gemini មិនបានបញ្ជូនទិន្នន័យ JSON ត្រឹមត្រូវទេ។ សូមព្យាយាមម្តងទៀត ឬប្តូរម៉ូដែល។")


def _normalize_segments(raw_segments: List[Dict], video_duration: float) -> List[Dict]:
    """Validate and clean timestamps, speakers, and Khmer text."""
    valid_speakers = set(SPEAKER_PROFILES.keys())
    cleaned = []
    for item in raw_segments:
        if not isinstance(item, dict):
            continue
        khmer_text = clean_text_for_tts(str(item.get("khmer", "")))
        if not khmer_text:
            continue
        try:
            start = max(0.0, float(item.get("start", 0.0)))
            end = float(item.get("end", start + 2.0))
        except (ValueError, TypeError):
            continue

        if video_duration > 0:
            start = min(start, max(0.0, video_duration - 0.2))
            end = min(end, video_duration)
        if end <= start + 0.15:
            end = start + 1.5

        speaker = str(item.get("speaker", "M1")).strip().upper()
        if speaker == "M":
            speaker = "M1"
        elif speaker == "F":
            speaker = "F1"
        elif speaker not in valid_speakers:
            speaker = "M1" if speaker.startswith("M") else ("F1" if speaker.startswith("F") else "N")

        cleaned.append({
            "start": round(start, 2),
            "end": round(end, 2),
            "speaker": speaker,
            "emotion": str(item.get("emotion", "natural")).strip(),
            "original": str(item.get("original", "")).strip(),
            "khmer": khmer_text,
        })

    cleaned.sort(key=lambda x: x["start"])
    return cleaned


def analyze_and_translate_drama(
    media_path: str,
    mime_type: str,
    video_duration: float,
    api_keys: List[str],
    model_name: str,
    source_language: str,
    style_instruction: str,
    status_callback: Optional[Callable[[str], None]] = None,
) -> List[Dict]:
    """
    Upload audio/video to Gemini and generate timed, speaker-tagged Khmer dubbing script.
    Includes automatic retry and automatic model fallback when 503 UNAVAILABLE occurs.
    """
    if not api_keys:
        raise ValueError("មិនមាន Gemini API Key ទេ!")

    src_hint = (
        "Auto-detect the spoken language (likely Chinese, English, Thai, Korean, or Japanese)."
        if source_language.startswith("ស្វែងរក")
        else f"The spoken language is {source_language}."
    )

    prompt = f"""You are an expert Khmer drama dubbing director and script translator.
Analyze the entire uploaded media (total duration: {video_duration:.2f} seconds).
{src_hint}

Style Guideline:
{style_instruction}

Instructions:
1. Transcribe EVERY spoken dialogue line accurately with precise decimal timestamps in seconds (`start` and `end`).
2. Identify each speaker's gender and distinct character role consistently throughout the video using ONLY these tags:
   - "M1" = main male speaker
   - "M2" = second male speaker (deeper/older/antagonist)
   - "M3" = third male speaker (younger/energetic)
   - "F1" = main female speaker
   - "F2" = second female speaker (sharp/higher/antagonist)
   - "F3" = third female speaker (older/gentle)
   - "N"  = narrator / voiceover
3. Translate each line into PURE, natural spoken Khmer suitable for Text-to-Speech voice acting.
   - CRITICAL: In the "khmer" field, write ONLY speakable Khmer words. Do NOT include any Chinese characters, English words, emojis, stage directions like (សើច) or [យំ], or punctuation-only lines like "...".
   - Match the length of the Khmer sentence to the original duration so the voice actor can speak it smoothly without rushing.
4. Do NOT skip spoken dialogue. Do NOT translate background music lyrics unless spoken as part of the story.
5. Return ONLY a valid JSON array of objects with these exact keys:
   - "start": float (seconds with 2 decimals, e.g. 1.25)
   - "end": float (seconds with 2 decimals, e.g. 3.60)
   - "speaker": string ("M1", "M2", "M3", "F1", "F2", "F3", or "N")
   - "emotion": string (brief English mood like "angry", "sad", "teasing", "calm", "shocked", "romantic")
   - "original": string (original transcript)
   - "khmer": string (pure speakable Khmer translation)
"""

    candidate_models = _build_model_candidates(model_name, FALLBACK_MODEL_CHAIN)
    last_error = None

    for idx, api_key in enumerate(api_keys):
        client = genai.Client(api_key=api_key)
        uploaded_file = None
        try:
            if status_callback:
                status_callback(f"☁️ កំពុងបញ្ជូនសំឡេងទៅ Gemini (Key #{idx + 1})...")
            uploaded_file = client.files.upload(file=media_path, config={"mime_type": mime_type})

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
                            retry_txt = f" (សាកល្បងម្តងទៀត #{attempt + 1})" if attempt > 0 else ""
                            status_callback(f"🧠 Gemini (`{cur_model}`){retry_txt} កំពុងស្តាប់ បំបែកតួអង្គ និងបកប្រែជាភាសាខ្មែរ...")

                        response = client.models.generate_content(
                            model=cur_model,
                            contents=[uploaded_file, prompt],
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                temperature=0.35,
                            ),
                        )

                        raw_items = _extract_json_array(response.text)
                        segments = _normalize_segments(raw_items, video_duration)
                        if not segments:
                            raise ValueError("រកមិនឃើញប្រយោគសន្ទនានៅក្នុងវីដេអូនេះទេ។")
                        return segments

                    except Exception as e:
                        last_error = e
                        if _is_transient_error(e):
                            if attempt < max_attempts - 1:
                                if status_callback:
                                    status_callback(f"⏳ `{cur_model}` កំពុងមានអ្នកប្រើច្រើន (503) — កំពុងរង់ចាំ 3 វិនាទី រួចសាកល្បងម្តងទៀត...")
                                time.sleep(3)
                                continue
                            elif m_idx < len(candidate_models) - 1:
                                next_m = candidate_models[m_idx + 1]
                                if status_callback:
                                    status_callback(f"🔄 `{cur_model}` ជាប់រវល់ (503) — កំពុងប្តូរទៅ `{next_m}` ដោយស្វ័យប្រវត្តិ...")
                                time.sleep(1.5)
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

    raise RuntimeError(f"ការបកប្រែជាមួយ Gemini បរាជ័យ៖ {last_error}")


# ==========================================
# AI Voice Synthesis (Edge-TTS + Gemini TTS + Cross-Fallback)
# ==========================================
def save_audio_bytes_as_wav(raw_bytes: bytes, out_wav: str, sample_rate: int = 24000) -> None:
    """Save either complete WAV bytes or raw 16-bit mono PCM bytes cleanly as a WAV file."""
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
    emotion: str,
    out_wav: str,
    api_key: str,
    tts_model: str = "gemini-3.8-flash-tts",
) -> None:
    """Synthesize expressive Khmer speech using Gemini TTS with automatic model fallback."""
    profile = SPEAKER_PROFILES.get(speaker, SPEAKER_PROFILES["M1"])
    voice_name = profile["gemini_voice"]
    client = genai.Client(api_key=api_key)

    tts_candidates = _build_model_candidates(tts_model, FALLBACK_TTS_MODELS)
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
            last_err = RuntimeError(f"{cur_tts_model} មិនបានបញ្ជូនទិន្នន័យសំឡេងមកវិញទេ។")
        except Exception as e:
            last_err = e
            continue

    raise RuntimeError(f"Gemini TTS បរាជ័យ៖ {last_err}")


def _run_async_coro(coro):
    """Run an async coroutine safely even inside Streamlit worker threads."""
    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(coro)
    finally:
        loop.close()


async def _edge_tts_save(text: str, voice: str, out_mp3: str) -> None:
    # Call Edge-TTS WITHOUT pitch/rate SSML overrides to prevent Khmer NoAudioReceived errors
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(out_mp3)


def synthesize_line_edge_tts(text: str, speaker: str, out_wav: str) -> None:
    """
    Synthesize Khmer speech cleanly with Edge-TTS (no risky SSML pitch tags)
    and apply multi-character pitch shifting safely via FFmpeg.
    """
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
            last_err = RuntimeError("Edge-TTS returned empty audio file.")
        except Exception as e:
            last_err = e
            if attempt == 0:
                time.sleep(0.8)

    if last_err is not None:
        if os.path.exists(tmp_mp3):
            os.remove(tmp_mp3)
        raise last_err

    # Build FFmpeg filter: convert to 44.1kHz, apply character pitch shift cleanly, trim silence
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


def normalize_and_fit_segment(raw_wav: str, fitted_wav: str, max_slot_sec: float, max_speed: float = 1.42) -> None:
    """
    Ensure uniform 44.1kHz stereo WAV and gently speed up with atempo if the Khmer dubbing
    slightly exceeds the scene slot before the next line starts.
    """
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
    code, _, err = run_cmd(cmd)
    if code != 0 or not os.path.exists(fitted_wav):
        shutil.copyfile(raw_wav, fitted_wav)


def synthesize_all_segments(
    segments: List[Dict],
    work_dir: str,
    voice_engine: str,
    api_keys: List[str],
    video_duration: float,
    tts_model: str = "gemini-3.8-flash-tts",
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> Tuple[List[Dict], int]:
    """
    Generate fitted WAV clips for all segments with automatic cross-engine failover:
    - If Edge-TTS fails on a line (e.g. NoAudioReceived / cloud IP block), automatically falls back to Gemini TTS.
    - If Gemini TTS fails on a line (e.g. quota), automatically falls back to Edge-TTS.
    Returns (list of {'path': str, 'start': float}, fallback_count).
    """
    dub_clips = []
    fallback_count = 0
    total = len(segments)
    key_idx = 0
    last_tts_error = None

    for i, seg in enumerate(segments):
        text = clean_text_for_tts(seg.get("khmer", ""))
        if not text:
            continue

        speaker = seg.get("speaker", "M1")
        emotion = seg.get("emotion", "natural")
        start = float(seg["start"])
        end = float(seg["end"])

        if i + 1 < total:
            next_start = float(segments[i + 1]["start"])
            max_slot = max(end - start, next_start - start - 0.08)
        else:
            max_slot = max(end - start, (video_duration - start) if video_duration > start else 4.0)

        raw_wav = os.path.join(work_dir, f"seg_{i:04d}_raw.wav")
        fit_wav = os.path.join(work_dir, f"seg_{i:04d}_fit.wav")

        if progress_callback:
            progress_callback(
                (i + 1) / max(total, 1),
                f"🎙️ កំពុងបង្កើតសំឡេង AI ({i + 1}/{total}) — [{speaker}] {text[:28]}...",
            )

        synthesized = False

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
                        emotion=emotion,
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

        if voice_engine == "gemini":
            synthesized = _try_gemini()
            if not synthesized:
                fallback_count += 1
                synthesized = _try_edge()
        else:
            synthesized = _try_edge()
            if not synthesized:
                # Edge-TTS failed (e.g., NoAudioReceived or cloud IP block) -> auto fallback to Gemini TTS!
                if progress_callback:
                    progress_callback(
                        (i + 1) / max(total, 1),
                        f"🔄 Edge-TTS ជាប់រវល់នៅប្រយោគ #{i + 1} — កំពុងប្តូរទៅ Gemini AI Voice ស្វ័យប្រវត្តិ...",
                    )
                fallback_count += 1
                synthesized = _try_gemini()

        if not synthesized or not os.path.exists(raw_wav):
            # Skip unpronounceable line gracefully rather than crashing the whole video
            continue

        normalize_and_fit_segment(raw_wav, fit_wav, max_slot_sec=max_slot)
        if os.path.exists(raw_wav):
            os.remove(raw_wav)

        dub_clips.append({"path": fit_wav, "start": start})

    if not dub_clips:
        raise RuntimeError(f"មិនអាចបង្កើតសំឡេង AI បានទេ (ទាំង Edge-TTS និង Gemini TTS)៖ {last_tts_error}")

    return dub_clips, fallback_count


# ==========================================
# RAM-Safe Batched FFmpeg Audio Mixing & Muxing
# ==========================================
def _mix_batch_to_wav(clips: List[Dict], out_wav: str) -> None:
    """Mix up to ~20 delayed audio clips into a single intermediate WAV without volume drop."""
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
    bgm_volume: float = 0.18,
    voice_volume: float = 1.25,
    status_callback: Optional[Callable[[str], None]] = None,
) -> str:
    """
    Combine all timed Khmer AI voice clips with the original video background audio
    using batched FFmpeg mixing and stream-copying video (-c:v copy) for ultra-fast, low-RAM rendering.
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
        status_callback("🎬 កំពុងបញ្ចូលសំឡេងខ្មែរទៅក្នុងវីដេអូ (Render MP4)...")

    vid_has_audio = has_audio_stream(video_path)
    if vid_has_audio and bgm_volume > 0.005:
        filter_complex = (
            f"[0:a]volume={bgm_volume:.2f}[bgm];"
            f"[1:a]volume={voice_volume:.2f}[vox];"
            f"[bgm][vox]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95[aout]"
        )
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", voice_track,
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            output_mp4,
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", voice_track,
            "-filter_complex", f"[1:a]volume={voice_volume:.2f},alimiter=limit=0.95[aout]",
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            output_mp4,
        ]

    code, _, err = run_cmd(cmd)
    if code != 0 or not os.path.exists(output_mp4):
        fallback_cmd = [c for c in cmd]
        v_idx = fallback_cmd.index("-c:v")
        fallback_cmd[v_idx + 1] = "libx264"
        fallback_cmd.insert(v_idx + 2, "-preset")
        fallback_cmd.insert(v_idx + 3, "veryfast")
        code2, _, err2 = run_cmd(fallback_cmd)
        if code2 != 0 or not os.path.exists(output_mp4):
            raise RuntimeError(f"Render វីដេអូបរាជ័យ៖ {err2[-300:]}")

    return output_mp4


# ==========================================
# Subtitle (.SRT) Export
# ==========================================
def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def generate_srt(segments: List[Dict], include_speaker: bool = False) -> str:
    """Build UTF-8 SRT subtitle content from segments."""
    lines = []
    for idx, seg in enumerate(segments, start=1):
        start_s = _fmt_srt_time(float(seg["start"]))
        end_s = _fmt_srt_time(float(seg["end"]))
        text = seg["khmer"].strip()
        if include_speaker:
            text = f"[{seg.get('speaker', 'M1')}] {text}"
        lines.append(f"{idx}\n{start_s} --> {end_s}\n{text}\n")
    return "\n".join(lines)
