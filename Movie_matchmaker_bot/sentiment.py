# ======================
# sentiment.py - mood detection (text + voice transcription)
# ======================
"""
Sentiment / mood detection:
- analyze_text_mood(text): returns mood label + score
- transcribe_voice(file_path): converts voice->text (uses SpeechRecognition google) then analyze

You can switch to a transformer model (commented) for better accuracy if you have GPU.
"""
import os
import tempfile
from typing import Tuple
import speech_recognition as sr
from pydub import AudioSegment

# Option A: Lightweight rule-based / mapping approach
EMOJI_MOOD_MAP = {
    "😀": "joy", "😄": "joy", "😊": "joy", "😢": "sad", "😔": "sad", "😭": "sad",
    "😡": "angry", "😠": "angry", "😱": "surprised", "🤔": "thoughtful", "😴": "relaxed",
    "😍": "romantic", "❤️": "romantic", "😐": "neutral", "😕": "confused"
}

def simple_text_mood(text: str) -> Tuple[str, float]:
    text_lower = text.lower()
    # quick keyword-based heuristics
    if any(w in text_lower for w in ["happy", "joy", "excited", "awesome", "love", "great"]):
        return "joy", 0.95
    if any(w in text_lower for w in ["sad", "depressed", "down", "lonely", "tragic"]):
        return "sad", 0.95
    if any(w in text_lower for w in ["angry", "mad", "furious", "annoyed"]):
        return "angry", 0.95
    if any(w in text_lower for w in ["scary", "horror", "terrified", "spooky"]):
        return "scared", 0.9
    if any(w in text_lower for w in ["romantic", "date", "love", "crush"]):
        return "romantic", 0.9
    # fallback neutral
    return "neutral", 0.6

# Optional: use transformers for better classification (uncomment if installed & desired)
# from transformers import pipeline
# classifier = pipeline("sentiment-analysis")  # might be generic positive/negative; you'd need a mood model

def analyze_text_mood(text: str) -> Tuple[str, float]:
    # detect emoji
    for ch in text:
        if ch in EMOJI_MOOD_MAP:
            return EMOJI_MOOD_MAP[ch], 0.98
    # else use simple text heuristics
    return simple_text_mood(text)

def transcribe_voice_ogg(ogg_path: str) -> str:
    """
    Convert an OGG audio (Telegram voice note) to WAV and transcribe using Google's
    free speech recognition (requires connectivity).
    """
    r = sr.Recognizer()
    # convert ogg to wav using pydub
    sound = AudioSegment.from_file(ogg_path, format="ogg")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    sound.export(wav_path, format="wav")
    with sr.AudioFile(wav_path) as source:
        audio = r.record(source)
    try:
        text = r.recognize_google(audio)  # free, but rate-limited
    except sr.UnknownValueError:
        text = ""
    except sr.RequestError as e:
        text = ""
    return text
