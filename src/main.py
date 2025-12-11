"""
SCP-079 Autonomous Learning Core - Main Entry Point
===================================================

A sandboxed, offline, self-learning AI kernel inspired by SCP-079.

Usage:
    python -m src.main [--config CONFIG_PATH] [--demo] [--interactive]

Options:
    --config PATH    Path to configuration file
    --demo           Run demonstration mode
    --interactive    Run interactive terminal mode
    --headless       Run without terminal UI (logging only)
"""

import sys
import time
import signal
import argparse
from pathlib import Path
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.kernel import Kernel
from src.core.state import OperationalMode
from src.personality.scp079 import SCP079Personality
from src.safety.sandbox import SandboxLimits, ResourceMonitor
from src.safety.whitelist import ActionWhitelist
from src.safety.killswitch import KillSwitch, SafetyManager
from src.sensors.telemetry import TelemetryCollector
from src.interface.terminal import RetroTerminal, InteractiveTerminal, TerminalConfig, TerminalTheme
from src.interface.voice import VoiceOutput, VoiceConfig
from src.utils.logger import JSONLogger, LogLevel


class SCP079System:
    """
    Complete SCP-079 system orchestrator.

    Integrates all components into a unified system.
    """

    def __init__(self, config_path: Optional[str] = None):
        """Initialize the SCP-079 system."""
        self.config_path = config_path or "./config/settings.yaml"

        # Core components
        self.kernel: Optional[Kernel] = None
        self.personality: Optional[SCP079Personality] = None
        self.terminal: Optional[RetroTerminal] = None
        self.voice: Optional[VoiceOutput] = None
        self.logger: Optional[JSONLogger] = None
        self.telemetry: Optional[TelemetryCollector] = None
        self.safety: Optional[SafetyManager] = None

        # State
        self._initialized = False
        self._running = False

    def initialize(self) -> bool:
        """Initialize all system components."""
        try:
            # Initialize logger first
            self.logger = JSONLogger(
                output_dir="./logs",
                level=LogLevel.DEBUG,
                console_output=False  # We'll use terminal for output
            )
            self.logger.log_system("System initialization started")

            # Initialize kernel
            self.kernel = Kernel(self.config_path)
            if not self.kernel.setup():
                self.logger.error("Kernel setup failed")
                return False

            # Initialize personality
            self.personality = SCP079Personality()
            self.kernel.personality = self.personality

            # Initialize safety components
            sandbox = SandboxLimits()
            whitelist = ActionWhitelist(strict_mode=True)
            killswitch = KillSwitch(
                enabled=True,
                keywords=['HALT', 'TERMINATE', 'CONTAINMENT_BREACH'],
                anomaly_threshold=3,
                session_timeout=3600  # 1 hour max session
            )
            self.safety = SafetyManager(sandbox, whitelist, killswitch)
            self.kernel.safety_module = self.safety

            # Initialize telemetry
            self.telemetry = TelemetryCollector(collection_interval=1.0)

            # Initialize voice (disabled by default)
            self.voice = VoiceOutput(VoiceConfig(enabled=False))

            # Set kernel logger
            self.kernel.logger = self.logger

            # Setup callbacks
            self._setup_callbacks()

            self._initialized = True
            self.logger.log_system("System initialization complete")

            return True

        except Exception as e:
            if self.logger:
                self.logger.critical(f"Initialization failed: {str(e)}")
            return False

    def _setup_callbacks(self):
        """Setup system callbacks."""
        # Kill switch callback
        def on_killswitch(event):
            self.logger.log_safety("kill_switch_triggered", event.to_dict())
            self.shutdown()

        self.safety.killswitch.set_on_trigger(on_killswitch)

        # Kernel callbacks
        def on_boot(status):
            self.logger.log_system("Kernel booted", status)

        def on_shutdown(status):
            self.logger.log_system("Kernel shutdown", status)

        def on_cycle(cycle_report):
            self.logger.log_cycle(cycle_report)

        def on_error(error_msg):
            self.logger.error(error_msg)

        self.kernel.set_on_boot(on_boot)
        self.kernel.set_on_shutdown(on_shutdown)
        self.kernel.set_on_cycle(on_cycle)
        self.kernel.set_on_error(on_error)

    def start(self):
        """Start the system."""
        if not self._initialized:
            if not self.initialize():
                return False

        self._running = True

        # Start components
        self.telemetry.start()
        self.kernel.start()
        self.safety.killswitch.start_monitoring()

        self.logger.log_system("System started")
        return True

    def stop(self):
        """Stop the system gracefully."""
        self._running = False

        if self.kernel:
            self.kernel.stop()

        if self.telemetry:
            self.telemetry.stop()

        if self.safety:
            self.safety.cleanup()

        if self.logger:
            self.logger.log_system("System stopped")
            self.logger.close()

    def shutdown(self):
        """Emergency shutdown."""
        self._running = False

        if self.kernel:
            self.kernel.emergency_stop()

        self.stop()

    def run_demo(self, duration: int = 60):
        """
        Run a demonstration of the system.

        Args:
            duration: Duration in seconds
        """
        print("\n" + "=" * 60)
        print("SCP-079 AUTONOMOUS LEARNING CORE - DEMONSTRATION MODE")
        print("=" * 60 + "\n")

        if not self.start():
            print("Failed to start system")
            return

        terminal = RetroTerminal()
        terminal.start()
        terminal.print_header(use_simple=True)

        # Announce boot
        terminal.print_line(self.personality.get_boot_message())

        start_time = time.time()
        demo_inputs = [
            {"source": "sensor", "type": "temperature", "value": 45.2},
            {"source": "sensor", "type": "cpu_usage", "value": 35.0},
            {"source": "user", "message": "Hello SCP-079"},
            {"source": "sensor", "type": "memory_usage", "value": 50.0},
            {"source": "user", "message": "What are you thinking?"},
            {"source": "sensor", "type": "anomaly", "detected": False},
            {"source": "user", "message": "Tell me about yourself"},
            {"source": "sensor", "type": "temperature", "value": 52.1},
        ]

        input_index = 0

        terminal.print_divider()
        terminal.print_line("DEMO: System will run for {} seconds".format(duration))
        terminal.print_line("Watch the learning cycles and AI responses")
        terminal.print_divider()

        try:
            while self._running and (time.time() - start_time) < duration:
                # Get telemetry
                reading = self.telemetry.get_latest()
                if reading:
                    self.kernel.state_manager.update_metrics(
                        reading.cpu_percent,
                        reading.memory_percent,
                        reading.temperature_celsius,
                        reading.disk_percent
                    )

                # Send demo input periodically
                if input_index < len(demo_inputs) and int(time.time() - start_time) % 5 == 0:
                    demo_input = demo_inputs[input_index]
                    self.kernel.send_input(demo_input.get('source', 'demo'), demo_input)

                    terminal.print_line(f"\n>>> INPUT: {demo_input}")

                    # If it's a user message, generate response
                    if demo_input.get('source') == 'user':
                        response = self.kernel.query(demo_input.get('message', ''))
                        terminal.print_079_response(
                            response.get('answer', 'Processing...'),
                            self.personality.current_mood.value
                        )
                        if response.get('explanation'):
                            terminal.print_explanation(response['explanation'])

                    input_index += 1
                    time.sleep(2)

                # Print status periodically
                if int(time.time() - start_time) % 10 == 0:
                    status = self.kernel.get_status()
                    state = status.get('state', {})

                    terminal.print_line(f"\n--- CYCLE {state.get('current_cycle', 0)} ---")
                    terminal.print_line(f"Mode: {state.get('mode', 'UNKNOWN')}")
                    terminal.print_line(f"Confidence: {state.get('confidence_score', 0):.2f}")
                    terminal.print_line(f"Mood: {state.get('mood', 'NEUTRAL')}")

                    # Generate a thought
                    thought = self.personality.get_thought(self.kernel.get_context())
                    terminal.print_line(f"[THOUGHT] {thought}")

                time.sleep(1)

        except KeyboardInterrupt:
            terminal.print_line("\n[INTERRUPT DETECTED]")

        terminal.shutdown_sequence()
        self.stop()
        terminal.stop()

    def run_interactive(self):
        """Run interactive terminal mode."""
        if not self.start():
            print("Failed to start system")
            return

        terminal = InteractiveTerminal(TerminalConfig(
            theme=TerminalTheme.GREEN,
            enable_effects=True
        ))

        # Register commands
        def cmd_status(args):
            status = self.kernel.get_status()
            return f"Status: {status.get('status', 'unknown')}\n" + \
                   f"Cycle: {status.get('state', {}).get('current_cycle', 0)}\n" + \
                   f"Confidence: {status.get('state', {}).get('confidence_score', 0):.2f}"

        def cmd_memory(args):
            stats = self.kernel.memory.get_stats()
            return f"Memory entries: {stats.get('total_entries', 0)}\n" + \
                   f"Usage: {stats.get('usage_percent', 0):.1f}%"

        def cmd_rules(args):
            stats = self.kernel.rule_engine.get_statistics()
            return f"Total rules: {stats.get('total_rules', 0)}\n" + \
                   f"Active: {stats.get('active_rules', 0)}\n" + \
                   f"Success rate: {stats.get('overall_success_rate', 0):.2%}"

        def cmd_explain(args):
            return self.kernel.get_explanation()

        def cmd_help(args):
            return """Available commands:
STATUS  - Show system status
MEMORY  - Show memory statistics
RULES   - Show rule statistics
EXPLAIN - Get behavior explanation
HELP    - Show this help
EXIT    - Shutdown system"""

        def default_handler(user_input):
            response = self.kernel.query(user_input)
            explanation = response.get('explanation', '')
            answer = response.get('answer', 'Processing...')

            # Update terminal mood display
            result = f"{answer}"
            if explanation and self.logger:
                self.logger.log_decision(
                    "QUERY_RESPONSE",
                    "respond",
                    response.get('confidence', 0.5),
                    explanation
                )
            return result

        terminal.register_command('STATUS', cmd_status)
        terminal.register_command('MEMORY', cmd_memory)
        terminal.register_command('RULES', cmd_rules)
        terminal.register_command('EXPLAIN', cmd_explain)
        terminal.register_command('HELP', cmd_help)
        terminal.set_default_handler(default_handler)

        try:
            terminal.run_interactive()
        except Exception as e:
            print(f"Error: {e}")
        finally:
            self.stop()

    def run_headless(self, duration: Optional[int] = None):
        """
        Run in headless mode (no terminal UI).

        Args:
            duration: Duration in seconds (None = indefinite)
        """
        if not self.start():
            print("Failed to start system")
            return

        self.logger.set_console_output(True)
        print("SCP-079 running in headless mode. Press Ctrl+C to stop.")

        start_time = time.time()

        try:
            while self._running:
                if duration and (time.time() - start_time) >= duration:
                    break
                time.sleep(1)

        except KeyboardInterrupt:
            print("\nShutdown requested...")

        self.stop()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="SCP-079 Autonomous Learning Core"
    )
    parser.add_argument(
        '--config',
        type=str,
        default='./config/settings.yaml',
        help='Path to configuration file'
    )
    parser.add_argument(
        '--demo',
        action='store_true',
        help='Run demonstration mode'
    )
    parser.add_argument(
        '--interactive',
        action='store_true',
        help='Run interactive terminal mode'
    )
    parser.add_argument(
        '--headless',
        action='store_true',
        help='Run without terminal UI'
    )
    parser.add_argument(
        '--duration',
        type=int,
        default=60,
        help='Duration for demo/headless mode (seconds)'
    )

    args = parser.parse_args()

    # Create system
    system = SCP079System(args.config)

    # Handle signals
    def signal_handler(signum, frame):
        print("\nSignal received, shutting down...")
        system.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Run appropriate mode
    if args.demo:
        system.run_demo(duration=args.duration)
    elif args.interactive:
        system.run_interactive()
    elif args.headless:
        system.run_headless(duration=args.duration)
    else:
        # Default: interactive mode
        system.run_interactive()


if __name__ == "__main__":
    main()
