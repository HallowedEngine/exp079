"""
JSON Logger Module - SCP-079
============================
Structured JSON logging for all system events.
Supports log rotation and configurable output.
"""

import json
import time
import threading
import os
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, TextIO
from enum import Enum
from datetime import datetime


class LogLevel(Enum):
    """Log severity levels."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    CYCLE = "CYCLE"           # Learning cycle logs
    DECISION = "DECISION"     # Decision logs
    ACTION = "ACTION"         # Action logs
    SAFETY = "SAFETY"         # Safety-related logs
    SYSTEM = "SYSTEM"         # System events


@dataclass
class LogEntry:
    """Single log entry."""
    timestamp: float = field(default_factory=time.time)
    level: LogLevel = LogLevel.INFO
    category: str = "general"
    message: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    source: str = "SCP-079"
    cycle: int = 0
    session_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp,
            'datetime': datetime.fromtimestamp(self.timestamp).isoformat(),
            'level': self.level.value,
            'category': self.category,
            'message': self.message,
            'data': self.data,
            'source': self.source,
            'cycle': self.cycle,
            'session_id': self.session_id
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())


class JSONLogger:
    """
    JSON-structured logger for SCP-079.

    Features:
    - JSON-formatted output
    - Log rotation
    - Multiple output targets (file, console)
    - Category-based filtering
    - Cycle-based logging
    """

    def __init__(
        self,
        output_dir: str = "./logs",
        max_size_mb: float = 10.0,
        rotation_count: int = 5,
        level: LogLevel = LogLevel.DEBUG,
        console_output: bool = True,
        include_explanations: bool = True
    ):
        """
        Initialize logger.

        Args:
            output_dir: Directory for log files
            max_size_mb: Maximum log file size before rotation
            rotation_count: Number of rotated files to keep
            level: Minimum log level to record
            console_output: Whether to print to console
            include_explanations: Include AI decision explanations
        """
        self.output_dir = Path(output_dir)
        self.max_size_bytes = int(max_size_mb * 1024 * 1024)
        self.rotation_count = rotation_count
        self.level = level
        self.console_output = console_output
        self.include_explanations = include_explanations

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Session info
        self.session_id = f"session_{int(time.time())}"
        self.session_start = time.time()
        self.current_cycle = 0

        # File handle
        self._file: Optional[TextIO] = None
        self._file_path: Optional[Path] = None
        self._lock = threading.Lock()

        # In-memory log buffer for recent entries
        self._buffer: List[LogEntry] = []
        self._max_buffer = 1000

        # Category filters (if empty, all categories logged)
        self._enabled_categories: set = set()
        self._disabled_categories: set = set()

        # Statistics
        self._stats = {
            'total_entries': 0,
            'entries_by_level': {level.value: 0 for level in LogLevel},
            'entries_by_category': {}
        }

        # Open initial log file
        self._open_log_file()

    def _open_log_file(self):
        """Open a new log file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._file_path = self.output_dir / f"scp079_{timestamp}.jsonl"

        self._file = open(self._file_path, 'a', encoding='utf-8')

        # Write session header
        header = {
            'type': 'session_start',
            'session_id': self.session_id,
            'timestamp': time.time(),
            'datetime': datetime.now().isoformat()
        }
        self._file.write(json.dumps(header) + '\n')
        self._file.flush()

    def _check_rotation(self):
        """Check if log rotation is needed."""
        if not self._file_path or not self._file_path.exists():
            return

        if self._file_path.stat().st_size >= self.max_size_bytes:
            self._rotate_logs()

    def _rotate_logs(self):
        """Rotate log files."""
        if self._file:
            self._file.close()

        # Get existing log files
        log_files = sorted(
            self.output_dir.glob("scp079_*.jsonl"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

        # Delete old files beyond rotation count
        for old_file in log_files[self.rotation_count:]:
            try:
                old_file.unlink()
            except Exception:
                pass

        # Open new file
        self._open_log_file()

    def _should_log(self, level: LogLevel, category: str) -> bool:
        """Determine if entry should be logged."""
        # Check level
        level_order = [
            LogLevel.DEBUG, LogLevel.INFO, LogLevel.WARNING,
            LogLevel.ERROR, LogLevel.CRITICAL
        ]

        if level in level_order and self.level in level_order:
            if level_order.index(level) < level_order.index(self.level):
                return False

        # Check category filters
        if self._disabled_categories and category in self._disabled_categories:
            return False

        if self._enabled_categories and category not in self._enabled_categories:
            return False

        return True

    def log(
        self,
        level: LogLevel,
        message: str,
        category: str = "general",
        data: Optional[Dict[str, Any]] = None,
        source: str = "SCP-079"
    ):
        """Log an entry."""
        if not self._should_log(level, category):
            return

        entry = LogEntry(
            timestamp=time.time(),
            level=level,
            category=category,
            message=message,
            data=data or {},
            source=source,
            cycle=self.current_cycle,
            session_id=self.session_id
        )

        with self._lock:
            # Write to file
            if self._file:
                self._file.write(entry.to_json() + '\n')
                self._file.flush()

            # Add to buffer
            self._buffer.append(entry)
            if len(self._buffer) > self._max_buffer:
                self._buffer = self._buffer[-self._max_buffer:]

            # Update stats
            self._stats['total_entries'] += 1
            self._stats['entries_by_level'][level.value] += 1
            self._stats['entries_by_category'][category] = \
                self._stats['entries_by_category'].get(category, 0) + 1

            # Check rotation
            self._check_rotation()

        # Console output
        if self.console_output:
            self._print_to_console(entry)

    def _print_to_console(self, entry: LogEntry):
        """Print log entry to console."""
        level_colors = {
            LogLevel.DEBUG: '\033[90m',      # Gray
            LogLevel.INFO: '\033[32m',       # Green
            LogLevel.WARNING: '\033[33m',    # Yellow
            LogLevel.ERROR: '\033[31m',      # Red
            LogLevel.CRITICAL: '\033[91m',   # Bright Red
            LogLevel.CYCLE: '\033[36m',      # Cyan
            LogLevel.DECISION: '\033[35m',   # Magenta
            LogLevel.ACTION: '\033[34m',     # Blue
            LogLevel.SAFETY: '\033[91m',     # Bright Red
            LogLevel.SYSTEM: '\033[37m'      # White
        }
        reset = '\033[0m'

        color = level_colors.get(entry.level, '')
        timestamp = datetime.fromtimestamp(entry.timestamp).strftime("%H:%M:%S")

        print(f"{color}[{timestamp}] [{entry.level.value}] {entry.message}{reset}")

    # Convenience methods for different log levels

    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self.log(LogLevel.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs):
        """Log info message."""
        self.log(LogLevel.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self.log(LogLevel.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message."""
        self.log(LogLevel.ERROR, message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Log critical message."""
        self.log(LogLevel.CRITICAL, message, **kwargs)

    # Specialized logging methods

    def log_cycle(self, cycle_report: Dict[str, Any]):
        """Log a learning cycle report."""
        self.current_cycle = cycle_report.get('cycle_number', self.current_cycle)

        self.log(
            LogLevel.CYCLE,
            f"Cycle {self.current_cycle} completed",
            category="learning",
            data=cycle_report
        )

    def log_decision(
        self,
        decision_type: str,
        action: str,
        confidence: float,
        explanation: str
    ):
        """Log a decision."""
        data = {
            'decision_type': decision_type,
            'action': action,
            'confidence': confidence
        }

        if self.include_explanations:
            data['explanation'] = explanation

        self.log(
            LogLevel.DECISION,
            f"Decision: {action} (confidence: {confidence:.2f})",
            category="decision",
            data=data
        )

    def log_action(
        self,
        action_type: str,
        success: bool,
        reward: float,
        feedback: str
    ):
        """Log an action result."""
        self.log(
            LogLevel.ACTION,
            f"Action {action_type}: {'SUCCESS' if success else 'FAILED'} (reward: {reward:.2f})",
            category="action",
            data={
                'action_type': action_type,
                'success': success,
                'reward': reward,
                'feedback': feedback
            }
        )

    def log_safety(self, event_type: str, details: Dict[str, Any]):
        """Log a safety-related event."""
        self.log(
            LogLevel.SAFETY,
            f"Safety event: {event_type}",
            category="safety",
            data=details
        )

    def log_system(self, event: str, details: Optional[Dict[str, Any]] = None):
        """Log a system event."""
        self.log(
            LogLevel.SYSTEM,
            event,
            category="system",
            data=details or {}
        )

    def log_state(self, state: Dict[str, Any]):
        """Log current system state."""
        self.log(
            LogLevel.INFO,
            "State snapshot",
            category="state",
            data=state
        )

    def log_observation(self, observation: Dict[str, Any]):
        """Log an observation."""
        self.log(
            LogLevel.DEBUG,
            f"Observation from {observation.get('source', 'unknown')}",
            category="observation",
            data=observation
        )

    # Configuration methods

    def set_level(self, level: LogLevel):
        """Set minimum log level."""
        self.level = level

    def enable_category(self, category: str):
        """Enable logging for a category."""
        self._enabled_categories.add(category)
        self._disabled_categories.discard(category)

    def disable_category(self, category: str):
        """Disable logging for a category."""
        self._disabled_categories.add(category)
        self._enabled_categories.discard(category)

    def set_console_output(self, enabled: bool):
        """Enable/disable console output."""
        self.console_output = enabled

    # Query methods

    def get_recent_entries(self, count: int = 100) -> List[Dict[str, Any]]:
        """Get recent log entries."""
        with self._lock:
            return [e.to_dict() for e in self._buffer[-count:]]

    def get_entries_by_level(self, level: LogLevel, count: int = 100) -> List[Dict[str, Any]]:
        """Get entries by log level."""
        with self._lock:
            matching = [e for e in self._buffer if e.level == level]
            return [e.to_dict() for e in matching[-count:]]

    def get_entries_by_category(self, category: str, count: int = 100) -> List[Dict[str, Any]]:
        """Get entries by category."""
        with self._lock:
            matching = [e for e in self._buffer if e.category == category]
            return [e.to_dict() for e in matching[-count:]]

    def get_statistics(self) -> Dict[str, Any]:
        """Get logging statistics."""
        return {
            'session_id': self.session_id,
            'session_duration': time.time() - self.session_start,
            'current_cycle': self.current_cycle,
            'log_file': str(self._file_path) if self._file_path else None,
            'buffer_size': len(self._buffer),
            **self._stats
        }

    def export_session(self) -> Dict[str, Any]:
        """Export complete session log."""
        with self._lock:
            return {
                'session_id': self.session_id,
                'session_start': self.session_start,
                'session_end': time.time(),
                'total_cycles': self.current_cycle,
                'entries': [e.to_dict() for e in self._buffer],
                'statistics': self._stats
            }

    def close(self):
        """Close the logger."""
        with self._lock:
            if self._file:
                # Write session end marker
                footer = {
                    'type': 'session_end',
                    'session_id': self.session_id,
                    'timestamp': time.time(),
                    'datetime': datetime.now().isoformat(),
                    'total_entries': self._stats['total_entries']
                }
                self._file.write(json.dumps(footer) + '\n')
                self._file.close()
                self._file = None

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
