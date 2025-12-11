"""
Sandbox Module - SCP-079
========================
Implements resource limits and sandboxing for the AI system.
Ensures the system cannot exceed defined resource boundaries.
"""

import os
import time
import threading
from dataclasses import dataclass
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path
from enum import Enum

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False


class ResourceStatus(Enum):
    """Status of resource usage."""
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    EXCEEDED = "EXCEEDED"


@dataclass
class ResourceLimits:
    """Defines resource limits for the sandbox."""
    max_cpu_percent: float = 50.0      # Maximum CPU usage
    max_ram_mb: float = 256.0          # Maximum RAM in MB
    max_memory_db_mb: float = 20.0     # Maximum persistent memory size
    max_file_size_kb: float = 1024.0   # Maximum single file size
    max_total_files: int = 100         # Maximum number of files
    max_threads: int = 10              # Maximum concurrent threads
    warning_threshold: float = 0.8     # Warning at 80% of limit
    critical_threshold: float = 0.95   # Critical at 95% of limit


@dataclass
class ResourceUsage:
    """Current resource usage snapshot."""
    cpu_percent: float = 0.0
    ram_mb: float = 0.0
    ram_percent: float = 0.0
    memory_db_mb: float = 0.0
    file_count: int = 0
    thread_count: int = 0
    timestamp: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            'cpu_percent': self.cpu_percent,
            'ram_mb': self.ram_mb,
            'ram_percent': self.ram_percent,
            'memory_db_mb': self.memory_db_mb,
            'file_count': self.file_count,
            'thread_count': self.thread_count,
            'timestamp': self.timestamp
        }


class SandboxLimits:
    """
    Sandbox limit enforcement.

    Monitors resource usage and enforces limits to prevent
    the AI system from consuming excessive resources.
    """

    def __init__(
        self,
        limits: Optional[ResourceLimits] = None,
        allowed_paths: Optional[List[str]] = None,
        blocked_syscalls: Optional[List[str]] = None
    ):
        self.limits = limits or ResourceLimits()
        self.allowed_paths = [Path(p).resolve() for p in (allowed_paths or ['./data/', './logs/'])]
        self.blocked_syscalls = blocked_syscalls or ['network', 'exec', 'fork']

        self._violations: List[Dict[str, Any]] = []
        self._current_usage = ResourceUsage()
        self._on_violation: Optional[Callable] = None

    def check_path_allowed(self, path: str) -> bool:
        """Check if a path is within allowed directories."""
        try:
            target = Path(path).resolve()
            return any(
                target == allowed or allowed in target.parents
                for allowed in self.allowed_paths
            )
        except (ValueError, OSError):
            return False

    def check_file_size(self, size_bytes: int) -> bool:
        """Check if file size is within limits."""
        size_kb = size_bytes / 1024
        return size_kb <= self.limits.max_file_size_kb

    def check_resource_status(self, resource: str, current: float, limit: float) -> ResourceStatus:
        """Determine resource status based on usage."""
        ratio = current / limit if limit > 0 else 0

        if ratio >= 1.0:
            return ResourceStatus.EXCEEDED
        elif ratio >= self.limits.critical_threshold:
            return ResourceStatus.CRITICAL
        elif ratio >= self.limits.warning_threshold:
            return ResourceStatus.WARNING
        else:
            return ResourceStatus.NORMAL

    def get_current_usage(self) -> ResourceUsage:
        """Get current resource usage."""
        usage = ResourceUsage(timestamp=time.time())

        if PSUTIL_AVAILABLE:
            process = psutil.Process()

            # CPU (averaged over short interval)
            usage.cpu_percent = process.cpu_percent(interval=0.1)

            # RAM
            mem_info = process.memory_info()
            usage.ram_mb = mem_info.rss / (1024 * 1024)
            usage.ram_percent = process.memory_percent()

            # Threads
            usage.thread_count = process.num_threads()

        # Count files in data directory
        data_path = Path('./data')
        if data_path.exists():
            usage.file_count = sum(1 for _ in data_path.rglob('*') if _.is_file())

            # Estimate memory DB size
            memory_file = data_path / 'memory' / 'core_memory.json'
            if memory_file.exists():
                usage.memory_db_mb = memory_file.stat().st_size / (1024 * 1024)

        self._current_usage = usage
        return usage

    def check_all_limits(self) -> Dict[str, Any]:
        """
        Check all resource limits.

        Returns dict with status for each resource and overall safety status.
        """
        usage = self.get_current_usage()

        results = {
            'timestamp': time.time(),
            'safe_to_proceed': True,
            'resources': {}
        }

        # Check CPU
        cpu_status = self.check_resource_status(
            'cpu', usage.cpu_percent, self.limits.max_cpu_percent
        )
        results['resources']['cpu'] = {
            'current': usage.cpu_percent,
            'limit': self.limits.max_cpu_percent,
            'status': cpu_status.value
        }

        # Check RAM
        ram_status = self.check_resource_status(
            'ram', usage.ram_mb, self.limits.max_ram_mb
        )
        results['resources']['ram'] = {
            'current': usage.ram_mb,
            'limit': self.limits.max_ram_mb,
            'status': ram_status.value
        }

        # Check Memory DB
        db_status = self.check_resource_status(
            'memory_db', usage.memory_db_mb, self.limits.max_memory_db_mb
        )
        results['resources']['memory_db'] = {
            'current': usage.memory_db_mb,
            'limit': self.limits.max_memory_db_mb,
            'status': db_status.value
        }

        # Check thread count
        thread_status = self.check_resource_status(
            'threads', usage.thread_count, self.limits.max_threads
        )
        results['resources']['threads'] = {
            'current': usage.thread_count,
            'limit': self.limits.max_threads,
            'status': thread_status.value
        }

        # Determine overall safety
        all_statuses = [
            cpu_status, ram_status, db_status, thread_status
        ]

        if any(s == ResourceStatus.EXCEEDED for s in all_statuses):
            results['safe_to_proceed'] = False
            self._record_violation('resource_exceeded', results)
        elif any(s == ResourceStatus.CRITICAL for s in all_statuses):
            results['safe_to_proceed'] = False
            self._record_violation('resource_critical', results)

        results['overall_status'] = (
            'EXCEEDED' if not results['safe_to_proceed']
            else 'WARNING' if any(s == ResourceStatus.WARNING for s in all_statuses)
            else 'NORMAL'
        )

        return results

    def _record_violation(self, violation_type: str, details: Dict[str, Any]):
        """Record a resource violation."""
        violation = {
            'type': violation_type,
            'timestamp': time.time(),
            'details': details
        }
        self._violations.append(violation)

        # Keep only recent violations
        if len(self._violations) > 100:
            self._violations = self._violations[-50:]

        # Trigger callback
        if self._on_violation:
            self._on_violation(violation)

    def set_on_violation(self, callback: Callable):
        """Set callback for violations."""
        self._on_violation = callback

    def get_violations(self) -> List[Dict[str, Any]]:
        """Get list of recorded violations."""
        return self._violations.copy()

    def to_dict(self) -> Dict[str, Any]:
        """Export sandbox state."""
        return {
            'limits': {
                'max_cpu_percent': self.limits.max_cpu_percent,
                'max_ram_mb': self.limits.max_ram_mb,
                'max_memory_db_mb': self.limits.max_memory_db_mb,
                'max_file_size_kb': self.limits.max_file_size_kb,
                'max_threads': self.limits.max_threads
            },
            'allowed_paths': [str(p) for p in self.allowed_paths],
            'blocked_syscalls': self.blocked_syscalls,
            'current_usage': self._current_usage.to_dict(),
            'violation_count': len(self._violations)
        }


class ResourceMonitor:
    """
    Background resource monitoring.

    Continuously monitors resources and triggers alerts/actions
    when limits are approached or exceeded.
    """

    def __init__(
        self,
        sandbox: SandboxLimits,
        check_interval: float = 1.0
    ):
        self.sandbox = sandbox
        self.check_interval = check_interval

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._history: List[ResourceUsage] = []
        self._max_history = 300  # 5 minutes at 1s interval

        # Callbacks
        self._on_warning: Optional[Callable] = None
        self._on_critical: Optional[Callable] = None
        self._on_exceeded: Optional[Callable] = None

    def start(self):
        """Start background monitoring."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop background monitoring."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)

    def _monitor_loop(self):
        """Background monitoring loop."""
        while self._running:
            try:
                results = self.sandbox.check_all_limits()

                # Record history
                self._history.append(self.sandbox._current_usage)
                if len(self._history) > self._max_history:
                    self._history = self._history[-self._max_history:]

                # Trigger callbacks based on status
                status = results.get('overall_status', 'NORMAL')

                if status == 'EXCEEDED' and self._on_exceeded:
                    self._on_exceeded(results)
                elif status == 'CRITICAL' and self._on_critical:
                    self._on_critical(results)
                elif status == 'WARNING' and self._on_warning:
                    self._on_warning(results)

            except Exception:
                pass  # Don't crash the monitor on errors

            time.sleep(self.check_interval)

    def set_on_warning(self, callback: Callable):
        """Set callback for warning status."""
        self._on_warning = callback

    def set_on_critical(self, callback: Callable):
        """Set callback for critical status."""
        self._on_critical = callback

    def set_on_exceeded(self, callback: Callable):
        """Set callback for exceeded status."""
        self._on_exceeded = callback

    def get_history(self) -> List[Dict[str, Any]]:
        """Get resource usage history."""
        return [u.to_dict() for u in self._history]

    def get_average_usage(self, seconds: int = 60) -> Dict[str, float]:
        """Get average resource usage over specified seconds."""
        cutoff_time = time.time() - seconds
        recent = [u for u in self._history if u.timestamp >= cutoff_time]

        if not recent:
            return {'cpu_percent': 0, 'ram_mb': 0, 'ram_percent': 0}

        return {
            'cpu_percent': sum(u.cpu_percent for u in recent) / len(recent),
            'ram_mb': sum(u.ram_mb for u in recent) / len(recent),
            'ram_percent': sum(u.ram_percent for u in recent) / len(recent)
        }

    @property
    def is_running(self) -> bool:
        return self._running
