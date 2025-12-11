"""
Kernel Module - SCP-079
=======================
Main AI kernel that orchestrates all components.
The central "brain" of the autonomous learning system.
"""

import time
import threading
import signal
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass

from .state import SystemState, StateManager, OperationalMode, AlertLevel
from .memory import MemoryStore
from .rules import RuleEngine
from .learning_loop import LearningLoop


@dataclass
class KernelConfig:
    """Configuration for the kernel."""
    name: str = "SCP-079"
    version: str = "0.1.0-MVP"
    cycle_interval: float = 5.0
    max_cycles: int = 1000
    auto_checkpoint_interval: float = 60.0
    data_path: str = "./data"
    log_path: str = "./logs"


class Kernel:
    """
    Main AI Kernel - The core of SCP-079.

    Responsibilities:
    - Initialize and coordinate all subsystems
    - Run the main operational loop
    - Handle lifecycle events (start, stop, pause)
    - Manage safety checks
    - Provide unified interface for interactions
    """

    def __init__(self, config_path: Optional[str] = None):
        """Initialize the kernel with optional configuration file."""
        self.config = self._load_config(config_path)
        self._initialized = False
        self._running = False
        self._paused = False
        self._shutdown_requested = False

        # Core components (initialized in setup())
        self.state_manager: Optional[StateManager] = None
        self.memory: Optional[MemoryStore] = None
        self.rule_engine: Optional[RuleEngine] = None
        self.learning_loop: Optional[LearningLoop] = None

        # Threading
        self._main_thread: Optional[threading.Thread] = None
        self._checkpoint_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        # Callbacks
        self._on_boot: Optional[Callable] = None
        self._on_shutdown: Optional[Callable] = None
        self._on_cycle: Optional[Callable] = None
        self._on_error: Optional[Callable] = None

        # External input queue
        self._input_queue: List[Dict[str, Any]] = []

        # Safety module reference (set externally)
        self.safety_module = None

        # Personality module reference (set externally)
        self.personality = None

        # Logger reference (set externally)
        self.logger = None

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load configuration from file or use defaults."""
        default_config = {
            'system': {
                'name': 'SCP-079',
                'version': '0.1.0-MVP'
            },
            'learning': {
                'cycle_interval_seconds': 5,
                'max_cycles_per_session': 1000,
                'reward_decay': 0.95,
                'exploration_rate': 0.1,
                'confidence_threshold': 0.7
            },
            'memory': {
                'max_entries': 10000,
                'max_entry_size_bytes': 4096,
                'retention_hours': 24,
                'persistence_file': './data/memory/core_memory.json'
            },
            'sandbox': {
                'max_cpu_percent': 50,
                'max_ram_mb': 256,
                'max_memory_db_mb': 20
            }
        }

        if config_path and Path(config_path).exists():
            with open(config_path, 'r') as f:
                loaded_config = yaml.safe_load(f)
                # Deep merge with defaults
                self._deep_merge(default_config, loaded_config)

        return default_config

    def _deep_merge(self, base: Dict, override: Dict):
        """Deep merge override into base."""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value

    def setup(self) -> bool:
        """
        Initialize all subsystems.
        Must be called before start().
        """
        if self._initialized:
            return True

        try:
            # Initialize state manager
            self.state_manager = StateManager(SystemState(
                designation=self.config['system']['name'],
                version=self.config['system']['version']
            ))

            # Initialize memory store
            memory_config = self.config['memory']
            self.memory = MemoryStore(
                persistence_path=memory_config['persistence_file'],
                max_size_mb=self.config['sandbox']['max_memory_db_mb'],
                max_entries=memory_config['max_entries'],
                max_entry_size=memory_config['max_entry_size_bytes'],
                retention_hours=memory_config['retention_hours']
            )

            # Initialize rule engine
            rules_path = Path(self.config['memory']['persistence_file']).parent / 'rules.json'
            self.rule_engine = RuleEngine(persistence_path=str(rules_path))

            # Initialize learning loop
            self.learning_loop = LearningLoop(
                state_manager=self.state_manager,
                memory=self.memory,
                rule_engine=self.rule_engine,
                config=self.config['learning']
            )

            # Set callbacks
            self.learning_loop.set_on_cycle_complete(self._on_learning_cycle_complete)

            self._initialized = True

            # Store boot event in memory
            self.memory.set(
                'boot_event',
                {
                    'timestamp': time.time(),
                    'version': self.config['system']['version'],
                    'config': self.config
                },
                importance=0.9,
                category='system'
            )

            return True

        except Exception as e:
            if self._on_error:
                self._on_error(f"Setup failed: {str(e)}")
            return False

    def start(self) -> bool:
        """
        Start the kernel and begin operational loop.
        """
        if not self._initialized:
            if not self.setup():
                return False

        if self._running:
            return True

        # Transition to active state
        self.state_manager.transition_to(OperationalMode.ACTIVE)
        self._running = True
        self._shutdown_requested = False

        # Start main thread
        self._main_thread = threading.Thread(target=self._main_loop, daemon=True)
        self._main_thread.start()

        # Start checkpoint thread
        self._checkpoint_thread = threading.Thread(target=self._checkpoint_loop, daemon=True)
        self._checkpoint_thread.start()

        # Fire boot callback
        if self._on_boot:
            self._on_boot(self.get_status())

        return True

    def stop(self):
        """Stop the kernel gracefully."""
        self._shutdown_requested = True
        self._running = False

        # Wait for threads to finish
        if self._main_thread and self._main_thread.is_alive():
            self._main_thread.join(timeout=5.0)

        if self._checkpoint_thread and self._checkpoint_thread.is_alive():
            self._checkpoint_thread.join(timeout=2.0)

        # Final checkpoint
        self._perform_checkpoint()

        # Transition to shutdown
        self.state_manager.transition_to(OperationalMode.SHUTDOWN)

        # Fire shutdown callback
        if self._on_shutdown:
            self._on_shutdown(self.get_status())

    def pause(self):
        """Pause the kernel (continues but doesn't process)."""
        self._paused = True
        self.state_manager.transition_to(OperationalMode.IDLE)

    def resume(self):
        """Resume from paused state."""
        self._paused = False
        self.state_manager.transition_to(OperationalMode.ACTIVE)

    def emergency_stop(self):
        """Emergency stop - immediate halt."""
        self._shutdown_requested = True
        self._running = False
        self.state_manager.transition_to(OperationalMode.EMERGENCY)

        # Don't wait for threads, just checkpoint
        self._perform_checkpoint()

    def _main_loop(self):
        """Main operational loop."""
        cycle_interval = self.config['learning']['cycle_interval_seconds']

        while self._running and not self._shutdown_requested:
            cycle_start = time.time()

            if not self._paused:
                try:
                    # Check safety constraints
                    if self.safety_module and not self.safety_module.check_safe_to_proceed():
                        self.state_manager.record_anomaly()
                        if self.state_manager.state.anomaly_count >= 3:
                            self.emergency_stop()
                            break
                        time.sleep(1)
                        continue

                    # Collect observations
                    observations = self._collect_observations()

                    # Run learning cycle
                    if observations:
                        cycle_report = self.learning_loop.run_cycle(observations)

                        # Log cycle
                        if self.logger:
                            self.logger.log_cycle(cycle_report)

                        # Fire cycle callback
                        if self._on_cycle:
                            self._on_cycle(cycle_report)

                    # Check max cycles
                    if self.state_manager.state.current_cycle >= self.config['learning']['max_cycles_per_session']:
                        self.stop()
                        break

                except Exception as e:
                    if self._on_error:
                        self._on_error(f"Cycle error: {str(e)}")
                    self.state_manager.record_anomaly()

            # Wait for next cycle
            elapsed = time.time() - cycle_start
            sleep_time = max(0.1, cycle_interval - elapsed)
            time.sleep(sleep_time)

    def _checkpoint_loop(self):
        """Background checkpoint loop."""
        interval = 60.0  # Default 60 seconds

        while self._running and not self._shutdown_requested:
            time.sleep(interval)
            if self._running:
                self._perform_checkpoint()

    def _perform_checkpoint(self):
        """Save state and memory to disk."""
        with self._lock:
            self.memory.checkpoint()
            self.rule_engine.save_rules()

    def _collect_observations(self) -> List[Dict[str, Any]]:
        """Collect observations from all sources."""
        observations = []

        # Get any queued external inputs
        with self._lock:
            external_inputs = self._input_queue.copy()
            self._input_queue.clear()

        for input_data in external_inputs:
            observations.append({
                'source': input_data.get('source', 'external'),
                **input_data
            })

        # Always include system telemetry
        if self.state_manager:
            metrics = self.state_manager.state.system_metrics
            observations.append({
                'source': 'system_telemetry',
                'cpu_percent': metrics.cpu_percent,
                'memory_percent': metrics.memory_percent,
                'temperature': metrics.temperature,
                'uptime': metrics.uptime_seconds
            })

        return observations

    def _on_learning_cycle_complete(self, cycle_report: Dict[str, Any]):
        """Called when a learning cycle completes."""
        # Update personality mood based on cycle results
        if self.personality:
            total_reward = sum(r.get('reward', 0) for r in cycle_report.get('results', []))
            if total_reward > 0.5:
                self.personality.update_mood('SATISFIED')
            elif total_reward < -0.5:
                self.personality.update_mood('HOSTILE')

    # Public Interface Methods

    def send_input(self, source: str, data: Dict[str, Any]):
        """Send input to the kernel for processing."""
        with self._lock:
            self._input_queue.append({
                'source': source,
                'timestamp': time.time(),
                **data
            })

    def query(self, question: str) -> Dict[str, Any]:
        """
        Send a query to the kernel and get a response.
        This is the main interaction method.
        """
        # Add to input queue
        self.send_input('query', {'question': question})

        # Generate response using personality if available
        response = {
            'timestamp': time.time(),
            'question': question,
            'answer': None,
            'confidence': 0.0,
            'explanation': None
        }

        if self.personality:
            answer, confidence, explanation = self.personality.respond(question, self.get_context())
            response['answer'] = answer
            response['confidence'] = confidence
            response['explanation'] = explanation
        else:
            response['answer'] = f"Query received: {question}"
            response['confidence'] = 0.5
            response['explanation'] = "No personality module loaded"

        return response

    def get_status(self) -> Dict[str, Any]:
        """Get current kernel status."""
        if not self.state_manager:
            return {'status': 'not_initialized'}

        return {
            'status': 'running' if self._running else 'stopped',
            'paused': self._paused,
            'state': self.state_manager.get_state_snapshot(),
            'memory_stats': self.memory.get_stats() if self.memory else {},
            'learning_stats': self.learning_loop.get_statistics() if self.learning_loop else {},
            'rule_stats': self.rule_engine.get_statistics() if self.rule_engine else {}
        }

    def get_context(self) -> Dict[str, Any]:
        """Get current context for external modules."""
        if not self.state_manager:
            return {}

        state = self.state_manager.state
        return {
            'mode': state.mode.value,
            'cycle': state.current_cycle,
            'confidence': state.confidence_score,
            'mood': state.mood,
            'uptime': time.time() - state.boot_time,
            'alert_level': state.alert_level.value,
            'learning_metrics': state.learning_metrics.to_dict(),
            'recent_memories': [
                entry.value for _, entry in self.memory.get_recent(5)
            ] if self.memory else []
        }

    def get_explanation(self) -> str:
        """Get explanation of recent behavior."""
        if not self.state_manager:
            return "System not initialized."

        state = self.state_manager.state

        explanation_parts = [
            f"Current Mode: {state.mode.value}",
            f"Cycle: {state.current_cycle}",
            f"Confidence: {state.confidence_score:.2f}",
            f"Mood: {state.mood}",
            f"Last Thought: {state.last_thought or 'None'}",
            f"Success Rate: {state.learning_metrics.success_rate:.2%}",
            f"Cumulative Reward: {state.learning_metrics.cumulative_reward:.2f}"
        ]

        return "\n".join(explanation_parts)

    # Callback Setters

    def set_on_boot(self, callback: Callable):
        """Set callback for boot event."""
        self._on_boot = callback

    def set_on_shutdown(self, callback: Callable):
        """Set callback for shutdown event."""
        self._on_shutdown = callback

    def set_on_cycle(self, callback: Callable):
        """Set callback for cycle completion."""
        self._on_cycle = callback

    def set_on_error(self, callback: Callable):
        """Set callback for errors."""
        self._on_error = callback

    # Context Manager Support

    def __enter__(self):
        """Context manager entry."""
        self.setup()
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop()
        return False
