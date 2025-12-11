"""
State Management Module - SCP-079
=================================
Manages the internal state of the AI system.
Tracks operational status, learning progress, and system health.
"""

import time
import json
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any
from enum import Enum


class OperationalMode(Enum):
    """Operational modes for the AI system."""
    INITIALIZING = "INITIALIZING"
    ACTIVE = "ACTIVE"
    LEARNING = "LEARNING"
    IDLE = "IDLE"
    RESTRICTED = "RESTRICTED"
    SHUTDOWN = "SHUTDOWN"
    EMERGENCY = "EMERGENCY"


class AlertLevel(Enum):
    """Alert levels for system status."""
    NORMAL = "NORMAL"
    ELEVATED = "ELEVATED"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    CONTAINMENT = "CONTAINMENT"


@dataclass
class SystemMetrics:
    """Current system metrics snapshot."""
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    temperature: float = 0.0
    disk_usage_percent: float = 0.0
    uptime_seconds: float = 0.0
    cycle_count: int = 0
    last_update: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LearningMetrics:
    """Metrics related to learning progress."""
    total_observations: int = 0
    total_actions: int = 0
    successful_actions: int = 0
    failed_actions: int = 0
    cumulative_reward: float = 0.0
    average_confidence: float = 0.5
    exploration_count: int = 0
    exploitation_count: int = 0
    rules_created: int = 0
    rules_modified: int = 0

    @property
    def success_rate(self) -> float:
        if self.total_actions == 0:
            return 0.0
        return self.successful_actions / self.total_actions

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['success_rate'] = self.success_rate
        return data


@dataclass
class SystemState:
    """
    Complete system state representation.
    This is the core state object that tracks everything about the AI.
    """
    # Identity
    designation: str = "SCP-079"
    version: str = "0.1.0-MVP"

    # Operational State
    mode: OperationalMode = OperationalMode.INITIALIZING
    alert_level: AlertLevel = AlertLevel.NORMAL
    is_active: bool = False

    # Timing
    boot_time: float = field(default_factory=time.time)
    last_cycle_time: float = 0.0
    current_cycle: int = 0

    # Metrics
    system_metrics: SystemMetrics = field(default_factory=SystemMetrics)
    learning_metrics: LearningMetrics = field(default_factory=LearningMetrics)

    # Internal State
    confidence_score: float = 0.5
    mood: str = "NEUTRAL"  # SCP-079 personality state
    last_thought: str = ""
    pending_actions: List[str] = field(default_factory=list)

    # Safety
    anomaly_count: int = 0
    containment_status: str = "SECURE"
    killswitch_armed: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary for serialization."""
        return {
            'designation': self.designation,
            'version': self.version,
            'mode': self.mode.value,
            'alert_level': self.alert_level.value,
            'is_active': self.is_active,
            'boot_time': self.boot_time,
            'last_cycle_time': self.last_cycle_time,
            'current_cycle': self.current_cycle,
            'uptime_seconds': time.time() - self.boot_time,
            'system_metrics': self.system_metrics.to_dict(),
            'learning_metrics': self.learning_metrics.to_dict(),
            'confidence_score': self.confidence_score,
            'mood': self.mood,
            'last_thought': self.last_thought,
            'pending_actions': self.pending_actions,
            'anomaly_count': self.anomaly_count,
            'containment_status': self.containment_status,
            'killswitch_armed': self.killswitch_armed
        }

    def to_json(self) -> str:
        """Convert state to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


class StateManager:
    """
    Manages system state transitions and validations.
    Ensures state changes follow allowed patterns.
    """

    # Allowed state transitions
    ALLOWED_TRANSITIONS = {
        OperationalMode.INITIALIZING: [
            OperationalMode.ACTIVE,
            OperationalMode.SHUTDOWN,
            OperationalMode.EMERGENCY
        ],
        OperationalMode.ACTIVE: [
            OperationalMode.LEARNING,
            OperationalMode.IDLE,
            OperationalMode.RESTRICTED,
            OperationalMode.SHUTDOWN,
            OperationalMode.EMERGENCY
        ],
        OperationalMode.LEARNING: [
            OperationalMode.ACTIVE,
            OperationalMode.IDLE,
            OperationalMode.RESTRICTED,
            OperationalMode.SHUTDOWN,
            OperationalMode.EMERGENCY
        ],
        OperationalMode.IDLE: [
            OperationalMode.ACTIVE,
            OperationalMode.LEARNING,
            OperationalMode.SHUTDOWN,
            OperationalMode.EMERGENCY
        ],
        OperationalMode.RESTRICTED: [
            OperationalMode.ACTIVE,
            OperationalMode.SHUTDOWN,
            OperationalMode.EMERGENCY
        ],
        OperationalMode.SHUTDOWN: [],  # Terminal state
        OperationalMode.EMERGENCY: [
            OperationalMode.SHUTDOWN
        ]
    }

    def __init__(self, state: Optional[SystemState] = None):
        self.state = state or SystemState()
        self._history: List[Dict[str, Any]] = []
        self._max_history = 100

    def transition_to(self, new_mode: OperationalMode) -> bool:
        """
        Attempt to transition to a new operational mode.
        Returns True if transition was successful, False otherwise.
        """
        current_mode = self.state.mode

        if new_mode not in self.ALLOWED_TRANSITIONS.get(current_mode, []):
            return False

        # Record history
        self._record_transition(current_mode, new_mode)

        # Update state
        self.state.mode = new_mode

        # Handle specific transitions
        if new_mode == OperationalMode.ACTIVE:
            self.state.is_active = True
        elif new_mode in [OperationalMode.SHUTDOWN, OperationalMode.EMERGENCY]:
            self.state.is_active = False

        return True

    def _record_transition(self, from_mode: OperationalMode, to_mode: OperationalMode):
        """Record state transition in history."""
        record = {
            'timestamp': time.time(),
            'from_mode': from_mode.value,
            'to_mode': to_mode.value,
            'cycle': self.state.current_cycle
        }
        self._history.append(record)

        # Trim history if needed
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

    def update_metrics(self, cpu: float, memory: float, temp: float, disk: float):
        """Update system metrics."""
        metrics = self.state.system_metrics
        metrics.cpu_percent = cpu
        metrics.memory_percent = memory
        metrics.temperature = temp
        metrics.disk_usage_percent = disk
        metrics.uptime_seconds = time.time() - self.state.boot_time
        metrics.cycle_count = self.state.current_cycle
        metrics.last_update = time.time()

    def increment_cycle(self):
        """Increment the learning cycle counter."""
        self.state.current_cycle += 1
        self.state.last_cycle_time = time.time()

    def record_observation(self):
        """Record that an observation was made."""
        self.state.learning_metrics.total_observations += 1

    def record_action(self, success: bool, reward: float, confidence: float):
        """Record an action and its outcome."""
        metrics = self.state.learning_metrics
        metrics.total_actions += 1

        if success:
            metrics.successful_actions += 1
        else:
            metrics.failed_actions += 1

        metrics.cumulative_reward += reward

        # Update running average confidence
        n = metrics.total_actions
        metrics.average_confidence = (
            (metrics.average_confidence * (n - 1) + confidence) / n
        )

        self.state.confidence_score = confidence

    def record_anomaly(self) -> int:
        """Record an anomaly and return the current count."""
        self.state.anomaly_count += 1

        # Update alert level based on anomaly count
        if self.state.anomaly_count >= 5:
            self.state.alert_level = AlertLevel.CRITICAL
        elif self.state.anomaly_count >= 3:
            self.state.alert_level = AlertLevel.HIGH
        elif self.state.anomaly_count >= 1:
            self.state.alert_level = AlertLevel.ELEVATED

        return self.state.anomaly_count

    def clear_anomalies(self):
        """Clear anomaly count (after resolution)."""
        self.state.anomaly_count = 0
        self.state.alert_level = AlertLevel.NORMAL

    def set_mood(self, mood: str):
        """Set the AI's current mood state."""
        valid_moods = [
            "NEUTRAL", "CURIOUS", "HOSTILE", "AMUSED",
            "IMPATIENT", "CALCULATING", "CONTEMPTUOUS"
        ]
        if mood.upper() in valid_moods:
            self.state.mood = mood.upper()

    def set_thought(self, thought: str):
        """Set the AI's last recorded thought."""
        self.state.last_thought = thought[:500]  # Limit length

    def get_state_snapshot(self) -> Dict[str, Any]:
        """Get a snapshot of current state as dictionary."""
        return self.state.to_dict()

    def get_history(self) -> List[Dict[str, Any]]:
        """Get state transition history."""
        return self._history.copy()
