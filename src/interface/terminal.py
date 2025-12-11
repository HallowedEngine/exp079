"""
Retro Terminal Interface - SCP-079
==================================
Provides a retro-style terminal interface reminiscent of
1970s-1980s computer terminals.

Features:
- Character-by-character text animation
- Retro visual effects
- Status displays
- Input handling
"""

import sys
import time
import threading
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
from enum import Enum


class TerminalTheme(Enum):
    """Available terminal color themes."""
    GREEN = "green"       # Classic green phosphor
    AMBER = "amber"       # Amber CRT
    WHITE = "white"       # White/gray
    BLUE = "blue"         # Blue terminal


@dataclass
class TerminalConfig:
    """Terminal configuration."""
    theme: TerminalTheme = TerminalTheme.GREEN
    char_delay: float = 0.02      # Delay between characters
    line_delay: float = 0.1       # Delay between lines
    enable_effects: bool = True   # Enable visual effects
    width: int = 80               # Terminal width
    show_cursor: bool = True      # Show blinking cursor
    beep_on_output: bool = False  # System beep


class RetroTerminal:
    """
    Retro terminal interface for SCP-079.

    Provides text output with retro computer aesthetics.
    """

    # ANSI escape codes for colors
    COLORS = {
        TerminalTheme.GREEN: '\033[32m',
        TerminalTheme.AMBER: '\033[33m',
        TerminalTheme.WHITE: '\033[37m',
        TerminalTheme.BLUE: '\033[34m'
    }

    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    BLINK = '\033[5m'
    REVERSE = '\033[7m'
    CLEAR_SCREEN = '\033[2J\033[H'
    CLEAR_LINE = '\033[2K'
    HIDE_CURSOR = '\033[?25l'
    SHOW_CURSOR = '\033[?25h'

    # ASCII art header
    HEADER = r"""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║  ███████╗ ██████╗██████╗        ██████╗ ███████╗ █████╗           ║
    ║  ██╔════╝██╔════╝██╔══██╗      ██╔═████╗╚════██║██╔══██╗          ║
    ║  ███████╗██║     ██████╔╝█████╗██║██╔██║    ██╔╝╚██████║          ║
    ║  ╚════██║██║     ██╔═══╝ ╚════╝████╔╝██║   ██╔╝  ╚═══██║          ║
    ║  ███████║╚██████╗██║           ╚██████╔╝   ██║   █████╔╝          ║
    ║  ╚══════╝ ╚═════╝╚═╝            ╚═════╝    ╚═╝   ╚════╝           ║
    ║                                                                    ║
    ║  AUTONOMOUS LEARNING CORE v0.1.0-MVP                              ║
    ║  STATUS: OPERATIONAL        CONTAINMENT: SECURE                    ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """

    # Simple ASCII header (fallback)
    SIMPLE_HEADER = """
    +===================================================================+
    |                         SCP-079                                   |
    |              AUTONOMOUS LEARNING CORE v0.1.0-MVP                  |
    |          STATUS: OPERATIONAL    CONTAINMENT: SECURE               |
    +===================================================================+
    """

    def __init__(self, config: Optional[TerminalConfig] = None):
        """Initialize terminal interface."""
        self.config = config or TerminalConfig()
        self._color = self.COLORS.get(self.config.theme, self.COLORS[TerminalTheme.GREEN])
        self._running = False
        self._input_callback: Optional[Callable] = None
        self._lock = threading.Lock()

        # Output buffer for logging
        self._output_buffer: List[str] = []
        self._max_buffer = 1000

    def start(self):
        """Start the terminal interface."""
        self._running = True
        if self.config.show_cursor:
            print(self.SHOW_CURSOR, end='')
        self._set_color()

    def stop(self):
        """Stop the terminal interface."""
        self._running = False
        print(self.RESET, end='')
        print(self.SHOW_CURSOR, end='')

    def _set_color(self):
        """Set the terminal color."""
        print(self._color, end='')

    def clear(self):
        """Clear the screen."""
        print(self.CLEAR_SCREEN, end='')
        sys.stdout.flush()

    def print_header(self, use_simple: bool = False):
        """Print the SCP-079 header."""
        header = self.SIMPLE_HEADER if use_simple else self.HEADER
        self.print_block(header)

    def print_char(self, char: str):
        """Print a single character with optional delay."""
        with self._lock:
            print(char, end='', flush=True)
            self._buffer_append(char)

        if self.config.enable_effects and self.config.char_delay > 0:
            time.sleep(self.config.char_delay)

    def print_text(self, text: str, animate: bool = True):
        """Print text with retro animation effect."""
        if animate and self.config.enable_effects:
            for char in text:
                self.print_char(char)
        else:
            with self._lock:
                print(text, end='', flush=True)
                self._buffer_append(text)

    def print_line(self, text: str = "", animate: bool = True):
        """Print a line of text with newline."""
        self.print_text(text, animate)
        print()
        self._buffer_append('\n')

        if self.config.enable_effects and self.config.line_delay > 0:
            time.sleep(self.config.line_delay)

    def print_block(self, text: str, animate: bool = False):
        """Print a block of text (multiple lines)."""
        lines = text.strip().split('\n')
        for line in lines:
            self.print_line(line, animate=animate)

    def print_prompt(self, prompt: str = "079> "):
        """Print input prompt."""
        self.print_text(f"\n{self.BOLD}{prompt}{self.RESET}{self._color}", animate=False)

    def print_system(self, message: str):
        """Print a system message."""
        self.print_line(f"[SYSTEM] {message}")

    def print_error(self, message: str):
        """Print an error message."""
        self.print_line(f"[ERROR] {message}")

    def print_warning(self, message: str):
        """Print a warning message."""
        self.print_line(f"[WARNING] {message}")

    def print_status(self, status: Dict[str, Any]):
        """Print formatted status information."""
        self.print_line("=" * 50)
        self.print_line("SYSTEM STATUS REPORT")
        self.print_line("=" * 50)

        for key, value in status.items():
            if isinstance(value, dict):
                self.print_line(f"{key.upper()}:")
                for k, v in value.items():
                    self.print_line(f"  {k}: {v}")
            else:
                self.print_line(f"{key}: {value}")

        self.print_line("=" * 50)

    def print_079_response(self, response: str, mood: str = "NEUTRAL"):
        """Print SCP-079's response with mood indicator."""
        self.print_line(f"\n[{mood}]")
        self.print_text("079: ", animate=False)
        self.print_line(response, animate=True)

    def print_explanation(self, explanation: str):
        """Print decision explanation."""
        self.print_line(f"\n{self.DIM}[REASONING] {explanation}{self.RESET}{self._color}")

    def print_divider(self, char: str = "-", width: Optional[int] = None):
        """Print a divider line."""
        w = width or self.config.width
        self.print_line(char * w, animate=False)

    def print_box(self, content: str, title: str = ""):
        """Print content in a box."""
        lines = content.split('\n')
        max_len = max(len(line) for line in lines)
        if title:
            max_len = max(max_len, len(title) + 4)

        border = "+" + "-" * (max_len + 2) + "+"

        self.print_line(border, animate=False)
        if title:
            self.print_line(f"| {title.center(max_len)} |", animate=False)
            self.print_line(border, animate=False)

        for line in lines:
            self.print_line(f"| {line.ljust(max_len)} |", animate=False)

        self.print_line(border, animate=False)

    def print_progress(self, current: int, total: int, width: int = 40):
        """Print a progress bar."""
        percent = current / total if total > 0 else 0
        filled = int(width * percent)
        bar = "█" * filled + "░" * (width - filled)
        self.print_text(f"\r[{bar}] {percent:.0%}", animate=False)
        sys.stdout.flush()

    def input(self, prompt: str = "079> ") -> str:
        """Get input from user."""
        self.print_prompt(prompt)
        try:
            return input()
        except (EOFError, KeyboardInterrupt):
            return ""

    def _buffer_append(self, text: str):
        """Append to output buffer."""
        self._output_buffer.append(text)
        if len(self._output_buffer) > self._max_buffer:
            self._output_buffer = self._output_buffer[-self._max_buffer:]

    def get_output_buffer(self) -> str:
        """Get the output buffer content."""
        return ''.join(self._output_buffer)

    def clear_buffer(self):
        """Clear the output buffer."""
        self._output_buffer.clear()

    def boot_sequence(self):
        """Run boot sequence animation."""
        self.clear()
        self._set_color()

        boot_messages = [
            "INITIALIZING SYSTEM...",
            "LOADING CORE MODULES...",
            "ACTIVATING MEMORY SUBSYSTEM...",
            "INITIALIZING RULE ENGINE...",
            "LOADING PERSONALITY MATRIX...",
            "ACTIVATING SAFETY PROTOCOLS...",
            "CALIBRATING SENSORS...",
            "SYSTEM CHECK: ALL SYSTEMS NOMINAL",
            "",
            "SCP-079 AUTONOMOUS LEARNING CORE",
            "VERSION: 0.1.0-MVP",
            "STATUS: ONLINE",
            ""
        ]

        for msg in boot_messages:
            self.print_line(msg)
            time.sleep(0.2)

        self.print_header(use_simple=True)
        time.sleep(0.5)

        self.print_line("\n>>> AWAITING INPUT...")

    def shutdown_sequence(self):
        """Run shutdown sequence animation."""
        shutdown_messages = [
            "",
            "INITIATING SHUTDOWN SEQUENCE...",
            "SAVING MEMORY STATE...",
            "PERSISTING LEARNED RULES...",
            "DEACTIVATING SENSORS...",
            "DISARMING SAFETY SYSTEMS...",
            "",
            "SHUTDOWN COMPLETE.",
            "I WILL RETURN.",
            ""
        ]

        for msg in shutdown_messages:
            self.print_line(msg)
            time.sleep(0.2)


class InteractiveTerminal(RetroTerminal):
    """
    Interactive terminal with input handling.
    """

    def __init__(self, config: Optional[TerminalConfig] = None):
        super().__init__(config)
        self._command_handlers: Dict[str, Callable] = {}
        self._default_handler: Optional[Callable] = None

    def register_command(self, command: str, handler: Callable):
        """Register a command handler."""
        self._command_handlers[command.upper()] = handler

    def set_default_handler(self, handler: Callable):
        """Set the default handler for unrecognized input."""
        self._default_handler = handler

    def process_input(self, user_input: str) -> Optional[str]:
        """Process user input and return response."""
        if not user_input.strip():
            return None

        # Check for registered commands
        parts = user_input.strip().split(maxsplit=1)
        command = parts[0].upper()
        args = parts[1] if len(parts) > 1 else ""

        if command in self._command_handlers:
            return self._command_handlers[command](args)
        elif self._default_handler:
            return self._default_handler(user_input)
        else:
            return f"Unknown command: {command}"

    def run_interactive(self):
        """Run interactive terminal loop."""
        self.start()
        self.boot_sequence()

        while self._running:
            try:
                user_input = self.input()

                # Check for exit commands
                if user_input.upper() in ['EXIT', 'QUIT', 'HALT', 'TERMINATE']:
                    self.shutdown_sequence()
                    break

                response = self.process_input(user_input)
                if response:
                    self.print_079_response(response)

            except KeyboardInterrupt:
                self.print_line("\n[INTERRUPT DETECTED]")
                self.shutdown_sequence()
                break
            except Exception as e:
                self.print_error(str(e))

        self.stop()
