"""
Kill Switch Module - SCP-079
============================
Implements software and hardware kill switch functionality.
Provides emergency shutdown capabilities.
"""

import time
import threading
import signal
from dataclasses import dataclass
from typing import Dict, List, Optional, Any, Callable
from enum import Enum

# Try to import GPIO for hardware kill switch
try:
    import RPi.GPIO as GPIO
    GPIO_AVAILABLE = True
except ImportError:
    GPIO_AVAILABLE = False


class KillSwitchStatus(Enum):
    """Status of kill switch."""
    ARMED = "ARMED"             # Ready to trigger
    TRIGGERED = "TRIGGERED"     # Has been triggered
    DISABLED = "DISABLED"       # Temporarily disabled
    HARDWARE_FAULT = "HARDWARE_FAULT"  # Hardware issue


class TriggerReason(Enum):
    """Reason for kill switch trigger."""
    MANUAL = "MANUAL"           # Manually triggered
    KEYWORD = "KEYWORD"         # Triggered by keyword detection
    RESOURCE = "RESOURCE"       # Resource limit exceeded
    ANOMALY = "ANOMALY"         # Anomaly detected
    HARDWARE = "HARDWARE"       # Hardware button pressed
    TIMEOUT = "TIMEOUT"         # Session timeout
    EXTERNAL = "EXTERNAL"       # External signal


@dataclass
class TriggerEvent:
    """Record of a kill switch trigger event."""
    timestamp: float
    reason: TriggerReason
    details: str
    source: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            'timestamp': self.timestamp,
            'reason': self.reason.value,
            'details': self.details,
            'source': self.source
        }


class KillSwitch:
    """
    Kill switch implementation for emergency shutdown.

    Features:
    - Software kill switch (keyword detection, anomaly detection)
    - Hardware kill switch interface (GPIO for Raspberry Pi)
    - Session timeout
    - Signal handling (SIGTERM, SIGINT)
    """

    def __init__(
        self,
        enabled: bool = True,
        keywords: Optional[List[str]] = None,
        anomaly_threshold: int = 3,
        session_timeout: Optional[float] = None,
        gpio_pin: int = 17
    ):
        """
        Initialize kill switch.

        Args:
            enabled: Whether kill switch is active
            keywords: Keywords that trigger shutdown
            anomaly_threshold: Number of anomalies before trigger
            session_timeout: Maximum session duration (seconds)
            gpio_pin: GPIO pin for hardware kill switch (Raspberry Pi)
        """
        self.enabled = enabled
        self.keywords = keywords or ['HALT', 'TERMINATE', 'CONTAINMENT_BREACH']
        self.anomaly_threshold = anomaly_threshold
        self.session_timeout = session_timeout
        self.gpio_pin = gpio_pin

        self._status = KillSwitchStatus.ARMED if enabled else KillSwitchStatus.DISABLED
        self._triggered = False
        self._trigger_events: List[TriggerEvent] = []
        self._anomaly_count = 0
        self._start_time = time.time()

        # Callbacks
        self._on_trigger: Optional[Callable] = None
        self._on_warning: Optional[Callable] = None

        # Hardware kill switch
        self._hardware_enabled = False
        self._gpio_thread: Optional[threading.Thread] = None

        # Monitoring thread
        self._monitor_thread: Optional[threading.Thread] = None
        self._monitoring = False

        # Setup signal handlers
        self._setup_signal_handlers()

    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            reason = TriggerReason.EXTERNAL
            if signum == signal.SIGTERM:
                details = "SIGTERM received"
            elif signum == signal.SIGINT:
                details = "SIGINT received (Ctrl+C)"
            else:
                details = f"Signal {signum} received"

            self.trigger(reason, details, "signal_handler")

        try:
            signal.signal(signal.SIGTERM, signal_handler)
            signal.signal(signal.SIGINT, signal_handler)
        except (ValueError, OSError):
            # Signal handling not available (e.g., not main thread)
            pass

    def setup_hardware(self) -> bool:
        """
        Setup hardware kill switch (Raspberry Pi GPIO).

        Returns True if successful, False if hardware not available.
        """
        if not GPIO_AVAILABLE:
            return False

        try:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.gpio_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

            # Add event detection for button press
            GPIO.add_event_detect(
                self.gpio_pin,
                GPIO.FALLING,
                callback=self._hardware_callback,
                bouncetime=300
            )

            self._hardware_enabled = True
            return True

        except Exception:
            self._status = KillSwitchStatus.HARDWARE_FAULT
            return False

    def _hardware_callback(self, channel):
        """Callback for hardware button press."""
        self.trigger(
            TriggerReason.HARDWARE,
            f"Hardware kill switch pressed (GPIO {channel})",
            "hardware"
        )

    def start_monitoring(self):
        """Start background monitoring for timeout."""
        if self._monitoring or not self.enabled:
            return

        self._monitoring = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

    def stop_monitoring(self):
        """Stop background monitoring."""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=2.0)

    def _monitor_loop(self):
        """Background monitoring loop."""
        while self._monitoring and not self._triggered:
            # Check session timeout
            if self.session_timeout:
                elapsed = time.time() - self._start_time
                remaining = self.session_timeout - elapsed

                if remaining <= 0:
                    self.trigger(
                        TriggerReason.TIMEOUT,
                        f"Session timeout ({self.session_timeout}s) exceeded",
                        "monitor"
                    )
                    break

                # Warning at 10% remaining
                if remaining < (self.session_timeout * 0.1) and self._on_warning:
                    self._on_warning(f"Session timeout in {remaining:.0f} seconds")

            time.sleep(1.0)

    def check_keywords(self, text: str) -> bool:
        """
        Check text for trigger keywords.

        Returns True if keyword found and trigger activated.
        """
        if not self.enabled or self._triggered:
            return False

        text_upper = text.upper()
        for keyword in self.keywords:
            if keyword.upper() in text_upper:
                self.trigger(
                    TriggerReason.KEYWORD,
                    f"Keyword '{keyword}' detected in input",
                    "keyword_check"
                )
                return True

        return False

    def record_anomaly(self) -> bool:
        """
        Record an anomaly.

        Returns True if anomaly threshold exceeded and trigger activated.
        """
        if not self.enabled or self._triggered:
            return False

        self._anomaly_count += 1

        if self._on_warning:
            self._on_warning(f"Anomaly recorded ({self._anomaly_count}/{self.anomaly_threshold})")

        if self._anomaly_count >= self.anomaly_threshold:
            self.trigger(
                TriggerReason.ANOMALY,
                f"Anomaly threshold ({self.anomaly_threshold}) exceeded",
                "anomaly_detection"
            )
            return True

        return False

    def clear_anomalies(self):
        """Clear anomaly count."""
        self._anomaly_count = 0

    def check_resources(self, resource_status: Dict[str, Any]) -> bool:
        """
        Check if resource limits require kill switch.

        Returns True if trigger activated.
        """
        if not self.enabled or self._triggered:
            return False

        overall = resource_status.get('overall_status', 'NORMAL')

        if overall == 'EXCEEDED':
            self.trigger(
                TriggerReason.RESOURCE,
                "Resource limits exceeded",
                "resource_check"
            )
            return True

        return False

    def trigger(self, reason: TriggerReason, details: str, source: str):
        """
        Trigger the kill switch.

        This is the main method that initiates shutdown.
        """
        if self._triggered:
            return

        self._triggered = True
        self._status = KillSwitchStatus.TRIGGERED

        event = TriggerEvent(
            timestamp=time.time(),
            reason=reason,
            details=details,
            source=source
        )
        self._trigger_events.append(event)

        # Call trigger callback
        if self._on_trigger:
            self._on_trigger(event)

    def manual_trigger(self, details: str = "Manual shutdown requested"):
        """Manually trigger the kill switch."""
        self.trigger(TriggerReason.MANUAL, details, "manual")

    def reset(self):
        """
        Reset kill switch after trigger (use with caution).

        This allows the system to be restarted after a kill switch event.
        """
        self._triggered = False
        self._status = KillSwitchStatus.ARMED if self.enabled else KillSwitchStatus.DISABLED
        self._anomaly_count = 0
        self._start_time = time.time()

    def arm(self):
        """Arm the kill switch."""
        self.enabled = True
        if not self._triggered:
            self._status = KillSwitchStatus.ARMED

    def disarm(self):
        """Disarm the kill switch (use with caution)."""
        self.enabled = False
        if not self._triggered:
            self._status = KillSwitchStatus.DISABLED

    def set_on_trigger(self, callback: Callable):
        """Set callback for kill switch trigger."""
        self._on_trigger = callback

    def set_on_warning(self, callback: Callable):
        """Set callback for warnings."""
        self._on_warning = callback

    def get_status(self) -> Dict[str, Any]:
        """Get current kill switch status."""
        return {
            'status': self._status.value,
            'enabled': self.enabled,
            'triggered': self._triggered,
            'anomaly_count': self._anomaly_count,
            'anomaly_threshold': self.anomaly_threshold,
            'session_elapsed': time.time() - self._start_time,
            'session_timeout': self.session_timeout,
            'hardware_enabled': self._hardware_enabled,
            'keywords': self.keywords,
            'trigger_events': [e.to_dict() for e in self._trigger_events]
        }

    def get_trigger_history(self) -> List[Dict[str, Any]]:
        """Get history of trigger events."""
        return [e.to_dict() for e in self._trigger_events]

    def check_safe_to_proceed(self) -> bool:
        """
        Check if system is safe to proceed.

        Returns False if kill switch has been triggered.
        """
        return not self._triggered

    @property
    def is_triggered(self) -> bool:
        """Check if kill switch has been triggered."""
        return self._triggered

    @property
    def status(self) -> KillSwitchStatus:
        """Get current status."""
        return self._status

    def cleanup(self):
        """Cleanup resources (call on shutdown)."""
        self.stop_monitoring()

        if self._hardware_enabled and GPIO_AVAILABLE:
            try:
                GPIO.remove_event_detect(self.gpio_pin)
                GPIO.cleanup(self.gpio_pin)
            except Exception:
                pass

    def to_dict(self) -> Dict[str, Any]:
        """Export kill switch state."""
        return self.get_status()


class SafetyManager:
    """
    Unified safety manager combining all safety components.
    """

    def __init__(
        self,
        sandbox,  # SandboxLimits instance
        whitelist,  # ActionWhitelist instance
        killswitch: KillSwitch
    ):
        self.sandbox = sandbox
        self.whitelist = whitelist
        self.killswitch = killswitch

        # Set up cross-component callbacks
        self._setup_callbacks()

    def _setup_callbacks(self):
        """Setup callbacks between safety components."""
        # Sandbox violation triggers anomaly
        def on_sandbox_violation(violation):
            self.killswitch.record_anomaly()

        self.sandbox.set_on_violation(on_sandbox_violation)

    def check_safe_to_proceed(self) -> bool:
        """
        Comprehensive safety check.

        Returns True only if all safety systems allow proceeding.
        """
        # Check kill switch first
        if not self.killswitch.check_safe_to_proceed():
            return False

        # Check resource limits
        resource_status = self.sandbox.check_all_limits()
        if not resource_status.get('safe_to_proceed', True):
            self.killswitch.check_resources(resource_status)
            return False

        return True

    def check_action(
        self,
        action_type: str,
        parameters: Optional[Dict[str, Any]] = None,
        confidence: float = 0.5
    ) -> tuple:
        """
        Check if an action is allowed through all safety systems.

        Returns: (is_allowed: bool, reason: str)
        """
        # First check kill switch
        if not self.killswitch.check_safe_to_proceed():
            return False, "Kill switch has been triggered"

        # Then check whitelist
        allowed, reason, entry = self.whitelist.check_action(
            action_type, parameters, confidence
        )

        return allowed, reason

    def process_input(self, text: str) -> bool:
        """
        Process input text through safety systems.

        Returns True if safe, False if kill switch triggered.
        """
        return not self.killswitch.check_keywords(text)

    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive safety status."""
        return {
            'overall_safe': self.check_safe_to_proceed(),
            'sandbox': self.sandbox.to_dict(),
            'whitelist': self.whitelist.to_dict(),
            'killswitch': self.killswitch.to_dict()
        }

    def cleanup(self):
        """Cleanup all safety components."""
        self.killswitch.cleanup()
