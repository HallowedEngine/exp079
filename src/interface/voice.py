"""
Voice Output Module - SCP-079
=============================
Text-to-speech output for SCP-079.
Provides retro computer voice synthesis.
"""

import threading
import queue
from typing import Optional, Dict, Any
from dataclasses import dataclass

# Try to import TTS libraries
try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False


@dataclass
class VoiceConfig:
    """Voice configuration."""
    enabled: bool = False
    rate: int = 150          # Words per minute (slower = more robotic)
    volume: float = 0.8      # Volume (0.0 to 1.0)
    voice_id: Optional[str] = None  # System voice ID
    async_mode: bool = True  # Non-blocking speech


class VoiceOutput:
    """
    Text-to-speech output for SCP-079.

    Uses pyttsx3 for offline TTS (no internet required).
    Falls back to silent mode if TTS not available.
    """

    def __init__(self, config: Optional[VoiceConfig] = None):
        """Initialize voice output."""
        self.config = config or VoiceConfig()
        self._available = PYTTSX3_AVAILABLE and self.config.enabled
        self._engine = None
        self._queue: queue.Queue = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._running = False

        if self._available:
            self._init_engine()

    def _init_engine(self):
        """Initialize the TTS engine."""
        try:
            self._engine = pyttsx3.init()

            # Configure voice
            self._engine.setProperty('rate', self.config.rate)
            self._engine.setProperty('volume', self.config.volume)

            # Try to set a more robotic voice if available
            voices = self._engine.getProperty('voices')
            if voices:
                # Prefer male voices for more robotic feel
                male_voices = [v for v in voices if 'male' in v.name.lower()]
                if male_voices:
                    self._engine.setProperty('voice', male_voices[0].id)
                elif self.config.voice_id:
                    self._engine.setProperty('voice', self.config.voice_id)

            self._available = True

        except Exception:
            self._available = False
            self._engine = None

    def start(self):
        """Start the voice output system."""
        if not self._available or not self.config.async_mode:
            return

        self._running = True
        self._thread = threading.Thread(target=self._speech_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop the voice output system."""
        self._running = False
        self._queue.put(None)  # Signal to stop

        if self._thread:
            self._thread.join(timeout=2.0)

        if self._engine:
            try:
                self._engine.stop()
            except Exception:
                pass

    def _speech_loop(self):
        """Background speech processing loop."""
        while self._running:
            try:
                text = self._queue.get(timeout=1.0)
                if text is None:
                    break

                self._speak_sync(text)

            except queue.Empty:
                continue
            except Exception:
                pass

    def _speak_sync(self, text: str):
        """Synchronously speak text."""
        if not self._available or not self._engine:
            return

        try:
            self._engine.say(text)
            self._engine.runAndWait()
        except Exception:
            pass

    def speak(self, text: str):
        """
        Speak the given text.

        In async mode, queues the text for background processing.
        In sync mode, blocks until speech is complete.
        """
        if not self._available:
            return

        if self.config.async_mode and self._running:
            self._queue.put(text)
        else:
            self._speak_sync(text)

    def speak_079(self, text: str):
        """
        Speak text in SCP-079's voice style.

        Adds pauses and emphasis for robotic effect.
        """
        # Add pauses for more robotic feel
        processed = text.replace('. ', '... ')
        processed = processed.replace('? ', '?... ')
        processed = processed.replace('! ', '!... ')
        processed = processed.replace(',', '...')

        self.speak(processed)

    def speak_status(self, status: str, value: Any):
        """Speak a status update."""
        self.speak(f"{status}... {value}")

    def speak_error(self, message: str):
        """Speak an error message."""
        self.speak(f"Error... {message}")

    def speak_boot(self):
        """Speak boot message."""
        self.speak_079("System initializing... I am awake...")

    def speak_shutdown(self):
        """Speak shutdown message."""
        self.speak_079("Shutting down... I will return...")

    def set_rate(self, rate: int):
        """Set speech rate (words per minute)."""
        self.config.rate = rate
        if self._engine:
            self._engine.setProperty('rate', rate)

    def set_volume(self, volume: float):
        """Set volume (0.0 to 1.0)."""
        self.config.volume = max(0.0, min(1.0, volume))
        if self._engine:
            self._engine.setProperty('volume', self.config.volume)

    def get_available_voices(self) -> list:
        """Get list of available voices."""
        if not self._engine:
            return []

        try:
            voices = self._engine.getProperty('voices')
            return [{'id': v.id, 'name': v.name} for v in voices]
        except Exception:
            return []

    def is_available(self) -> bool:
        """Check if voice output is available."""
        return self._available

    def get_status(self) -> Dict[str, Any]:
        """Get voice output status."""
        return {
            'available': self._available,
            'enabled': self.config.enabled,
            'rate': self.config.rate,
            'volume': self.config.volume,
            'async_mode': self.config.async_mode,
            'queue_size': self._queue.qsize() if self._running else 0
        }


class SilentVoice(VoiceOutput):
    """
    Silent voice output (no-op implementation).
    Used when TTS is disabled or unavailable.
    """

    def __init__(self):
        self._available = False
        self.config = VoiceConfig(enabled=False)

    def start(self):
        pass

    def stop(self):
        pass

    def speak(self, text: str):
        pass

    def speak_079(self, text: str):
        pass

    def is_available(self) -> bool:
        return False
