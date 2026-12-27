"""
PoyrazAI Voice (Speech-to-Text) Engine
Mikrofondan gelen sesi dinler ve metne dönüştürerek modele aktarır.
"""

import sys
from typing import Optional, Tuple

try:
    import speech_recognition as sr
except ImportError:
    sr = None


class VoiceEngine:
    """Ses Tanıma ve Komut Dinleyici."""

    def __init__(self):
        self.recognizer = sr.Recognizer() if sr else None

    def is_available(self) -> bool:
        return self.recognizer is not None

    def listen(self, duration_limit: int = 10) -> Tuple[bool, str]:
        """Mikrofonu dinler ve konuşmayı metne çevirir."""
        if not self.recognizer:
            return False, "SpeechRecognition kütüphanesi kurulu değil (pip install SpeechRecognition)."

        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.8)
                print("\n🎙️  Dinleniyor... (Konuşmayı bitirdiğinizde otomatik durur)")
                audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=duration_limit)
                print("⏳ Ses analiz ediliyor...")

                # Türkçe ses tanıma
                text = self.recognizer.recognize_google(audio, language="tr-TR")
                return True, text
        except sr.WaitTimeoutError:
            return False, "Ses algılanamadı (Zaman aşımı)."
        except sr.UnknownValueError:
            return False, "Söylenen anlaşılamadı. Lütfen tekrar deneyin."
        except Exception as e:
            return False, f"Mikrofon Hatası: {str(e)}"
