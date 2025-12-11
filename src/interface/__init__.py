"""
Interface Module - SCP-079
==========================
Contains user interface components:
- Retro terminal interface
- Voice output (text-to-speech)
"""

from .terminal import RetroTerminal, TerminalTheme
from .voice import VoiceOutput

__all__ = ['RetroTerminal', 'TerminalTheme', 'VoiceOutput']
