"""
Telemetry Module - SCP-079
==========================
Collects system telemetry data including:
- CPU usage and temperature
- Memory usage
- Disk usage
- Optional hardware sensors (Raspberry Pi)
"""

import time
import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path

# Try to import system monitoring libraries
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

# Try to import Raspberry Pi specific libraries
try:
    from gpiozero import CPUTemperature
    GPIOZERO_AVAILABLE = True
except ImportError:
    GPIOZERO_AVAILABLE = False


@dataclass
class TelemetryReading:
    """Single telemetry reading snapshot."""
    timestamp: float = field(default_factory=time.time)

    # CPU metrics
    cpu_percent: float = 0.0
    cpu_count: int = 1
    cpu_freq_mhz: float = 0.0

    # Temperature
    temperature_celsius: float = 0.0
    temperature_available: bool = False

    # Memory metrics
    memory_total_mb: float = 0.0
    memory_used_mb: float = 0.0
    memory_percent: float = 0.0

    # Disk metrics
    disk_total_gb: float = 0.0
    disk_used_gb: float = 0.0
    disk_percent: float = 0.0

    # Process metrics
    process_memory_mb: float = 0.0
    process_cpu_percent: float = 0.0
    process_threads: int = 1

    # System uptime
    system_uptime_seconds: float = 0.0
    boot_time: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp,
            'cpu': {
                'percent': self.cpu_percent,
                'count': self.cpu_count,
                'freq_mhz': self.cpu_freq_mhz
            },
            'temperature': {
                'celsius': self.temperature_celsius,
                'available': self.temperature_available
            },
            'memory': {
                'total_mb': self.memory_total_mb,
                'used_mb': self.memory_used_mb,
                'percent': self.memory_percent
            },
            'disk': {
                'total_gb': self.disk_total_gb,
                'used_gb': self.disk_used_gb,
                'percent': self.disk_percent
            },
            'process': {
                'memory_mb': self.process_memory_mb,
                'cpu_percent': self.process_cpu_percent,
                'threads': self.process_threads
            },
            'system': {
                'uptime_seconds': self.system_uptime_seconds,
                'boot_time': self.boot_time
            }
        }


class TelemetryCollector:
    """
    Collects system telemetry data.

    Supports:
    - Standard system metrics via psutil
    - Raspberry Pi temperature via gpiozero
    - Background collection with configurable interval
    """

    def __init__(
        self,
        collection_interval: float = 1.0,
        history_size: int = 300
    ):
        """
        Initialize telemetry collector.

        Args:
            collection_interval: Seconds between readings
            history_size: Number of readings to keep in history
        """
        self.collection_interval = collection_interval
        self.history_size = history_size

        self._history: List[TelemetryReading] = []
        self._latest: Optional[TelemetryReading] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        # Callbacks
        self._on_reading: Optional[Callable] = None
        self._on_threshold_exceeded: Optional[Callable] = None

        # Thresholds for alerts
        self._thresholds = {
            'cpu_percent': 80.0,
            'memory_percent': 85.0,
            'disk_percent': 90.0,
            'temperature_celsius': 70.0
        }

        # Capabilities
        self.psutil_available = PSUTIL_AVAILABLE
        self.temperature_available = GPIOZERO_AVAILABLE or self._check_linux_temp()

    def _check_linux_temp(self) -> bool:
        """Check if Linux thermal zone is available."""
        thermal_path = Path('/sys/class/thermal/thermal_zone0/temp')
        return thermal_path.exists()

    def collect(self) -> TelemetryReading:
        """
        Collect a single telemetry reading.
        """
        reading = TelemetryReading(timestamp=time.time())

        if PSUTIL_AVAILABLE:
            self._collect_psutil_metrics(reading)

        self._collect_temperature(reading)

        with self._lock:
            self._latest = reading
            self._history.append(reading)

            # Trim history
            if len(self._history) > self.history_size:
                self._history = self._history[-self.history_size:]

        # Check thresholds
        self._check_thresholds(reading)

        # Callback
        if self._on_reading:
            self._on_reading(reading)

        return reading

    def _collect_psutil_metrics(self, reading: TelemetryReading):
        """Collect metrics using psutil."""
        # CPU
        reading.cpu_percent = psutil.cpu_percent(interval=0.1)
        reading.cpu_count = psutil.cpu_count() or 1

        try:
            freq = psutil.cpu_freq()
            if freq:
                reading.cpu_freq_mhz = freq.current
        except Exception:
            pass

        # Memory
        mem = psutil.virtual_memory()
        reading.memory_total_mb = mem.total / (1024 * 1024)
        reading.memory_used_mb = mem.used / (1024 * 1024)
        reading.memory_percent = mem.percent

        # Disk
        try:
            disk = psutil.disk_usage('/')
            reading.disk_total_gb = disk.total / (1024 * 1024 * 1024)
            reading.disk_used_gb = disk.used / (1024 * 1024 * 1024)
            reading.disk_percent = disk.percent
        except Exception:
            pass

        # Process-specific
        try:
            process = psutil.Process()
            proc_mem = process.memory_info()
            reading.process_memory_mb = proc_mem.rss / (1024 * 1024)
            reading.process_cpu_percent = process.cpu_percent(interval=0.1)
            reading.process_threads = process.num_threads()
        except Exception:
            pass

        # System uptime
        reading.boot_time = psutil.boot_time()
        reading.system_uptime_seconds = time.time() - reading.boot_time

    def _collect_temperature(self, reading: TelemetryReading):
        """Collect temperature data."""
        # Try gpiozero (Raspberry Pi)
        if GPIOZERO_AVAILABLE:
            try:
                cpu_temp = CPUTemperature()
                reading.temperature_celsius = cpu_temp.temperature
                reading.temperature_available = True
                return
            except Exception:
                pass

        # Try Linux thermal zone
        thermal_path = Path('/sys/class/thermal/thermal_zone0/temp')
        if thermal_path.exists():
            try:
                with open(thermal_path, 'r') as f:
                    temp_millicelsius = int(f.read().strip())
                    reading.temperature_celsius = temp_millicelsius / 1000.0
                    reading.temperature_available = True
                    return
            except Exception:
                pass

        # Try psutil sensors
        if PSUTIL_AVAILABLE:
            try:
                temps = psutil.sensors_temperatures()
                if temps:
                    # Try common sensor names
                    for name in ['coretemp', 'cpu-thermal', 'cpu_thermal', 'acpitz']:
                        if name in temps and temps[name]:
                            reading.temperature_celsius = temps[name][0].current
                            reading.temperature_available = True
                            return
            except Exception:
                pass

        reading.temperature_available = False

    def _check_thresholds(self, reading: TelemetryReading):
        """Check if any thresholds are exceeded."""
        exceeded = []

        if reading.cpu_percent > self._thresholds['cpu_percent']:
            exceeded.append(('cpu_percent', reading.cpu_percent, self._thresholds['cpu_percent']))

        if reading.memory_percent > self._thresholds['memory_percent']:
            exceeded.append(('memory_percent', reading.memory_percent, self._thresholds['memory_percent']))

        if reading.disk_percent > self._thresholds['disk_percent']:
            exceeded.append(('disk_percent', reading.disk_percent, self._thresholds['disk_percent']))

        if reading.temperature_available and reading.temperature_celsius > self._thresholds['temperature_celsius']:
            exceeded.append(('temperature', reading.temperature_celsius, self._thresholds['temperature_celsius']))

        if exceeded and self._on_threshold_exceeded:
            self._on_threshold_exceeded(exceeded)

    def start(self):
        """Start background collection."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._collection_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop background collection."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)

    def _collection_loop(self):
        """Background collection loop."""
        while self._running:
            try:
                self.collect()
            except Exception:
                pass

            time.sleep(self.collection_interval)

    def get_latest(self) -> Optional[TelemetryReading]:
        """Get the most recent reading."""
        with self._lock:
            return self._latest

    def get_history(self, limit: Optional[int] = None) -> List[TelemetryReading]:
        """Get reading history."""
        with self._lock:
            if limit:
                return self._history[-limit:]
            return self._history.copy()

    def get_average(self, seconds: int = 60) -> Dict[str, float]:
        """Get average metrics over specified seconds."""
        cutoff = time.time() - seconds

        with self._lock:
            recent = [r for r in self._history if r.timestamp >= cutoff]

        if not recent:
            return {}

        return {
            'cpu_percent': sum(r.cpu_percent for r in recent) / len(recent),
            'memory_percent': sum(r.memory_percent for r in recent) / len(recent),
            'temperature_celsius': sum(r.temperature_celsius for r in recent) / len(recent),
            'disk_percent': sum(r.disk_percent for r in recent) / len(recent),
            'process_memory_mb': sum(r.process_memory_mb for r in recent) / len(recent)
        }

    def get_stats(self) -> Dict[str, Any]:
        """Get telemetry statistics."""
        with self._lock:
            if not self._history:
                return {'readings_count': 0}

            return {
                'readings_count': len(self._history),
                'oldest_reading': self._history[0].timestamp if self._history else None,
                'newest_reading': self._history[-1].timestamp if self._history else None,
                'collection_interval': self.collection_interval,
                'psutil_available': self.psutil_available,
                'temperature_available': self.temperature_available,
                'thresholds': self._thresholds
            }

    def set_threshold(self, metric: str, value: float):
        """Set a threshold value."""
        if metric in self._thresholds:
            self._thresholds[metric] = value

    def set_on_reading(self, callback: Callable):
        """Set callback for new readings."""
        self._on_reading = callback

    def set_on_threshold_exceeded(self, callback: Callable):
        """Set callback for threshold exceedance."""
        self._on_threshold_exceeded = callback

    def to_dict(self) -> Dict[str, Any]:
        """Export collector state."""
        return {
            'running': self._running,
            'latest': self._latest.to_dict() if self._latest else None,
            'stats': self.get_stats(),
            'average_1min': self.get_average(60),
            'average_5min': self.get_average(300)
        }

    @property
    def is_running(self) -> bool:
        return self._running
