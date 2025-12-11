"""
Learning Loop Module - SCP-079
==============================
Reinforcement learning loop with exploration/exploitation balance.
Handles observation, decision, action, and reward processing.
"""

import time
import random
import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple, Callable
from enum import Enum

from .state import SystemState, StateManager, OperationalMode
from .memory import MemoryStore, WorkingMemory
from .rules import RuleEngine, Rule, Condition, Action, ConditionOperator


class DecisionType(Enum):
    """Type of decision made."""
    EXPLOITATION = "EXPLOITATION"  # Use known best action
    EXPLORATION = "EXPLORATION"    # Try something new
    RANDOM = "RANDOM"              # Random action (fallback)
    RULE_BASED = "RULE_BASED"      # Direct rule match
    NO_ACTION = "NO_ACTION"        # No suitable action found


@dataclass
class Observation:
    """Represents a single observation from the environment."""
    observation_id: str
    timestamp: float
    source: str
    data: Dict[str, Any]
    is_novel: bool = False
    novelty_score: float = 0.0
    processed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            'observation_id': self.observation_id,
            'timestamp': self.timestamp,
            'source': self.source,
            'data': self.data,
            'is_novel': self.is_novel,
            'novelty_score': self.novelty_score,
            'processed': self.processed
        }


@dataclass
class Decision:
    """Represents a decision made by the system."""
    decision_id: str
    timestamp: float
    decision_type: DecisionType
    action: Optional[Action]
    confidence: float
    explanation: str
    rule_id: Optional[str] = None
    context_snapshot: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'decision_id': self.decision_id,
            'timestamp': self.timestamp,
            'decision_type': self.decision_type.value,
            'action': self.action.to_dict() if self.action else None,
            'confidence': self.confidence,
            'explanation': self.explanation,
            'rule_id': self.rule_id,
            'context_snapshot': self.context_snapshot
        }


@dataclass
class ActionResult:
    """Result of executing an action."""
    action: Action
    success: bool
    reward: float
    feedback: str
    side_effects: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'action': self.action.to_dict(),
            'success': self.success,
            'reward': self.reward,
            'feedback': self.feedback,
            'side_effects': self.side_effects
        }


class LearningLoop:
    """
    Main learning loop implementing reinforcement-style learning.

    Cycle:
    1. Observe environment
    2. Process observations
    3. Make decision (explore vs exploit)
    4. Execute action
    5. Receive reward/feedback
    6. Update knowledge
    """

    def __init__(
        self,
        state_manager: StateManager,
        memory: MemoryStore,
        rule_engine: RuleEngine,
        config: Dict[str, Any]
    ):
        self.state_manager = state_manager
        self.memory = memory
        self.rule_engine = rule_engine
        self.working_memory = WorkingMemory(memory)

        # Configuration
        self.cycle_interval = config.get('cycle_interval_seconds', 5)
        self.max_cycles = config.get('max_cycles_per_session', 1000)
        self.reward_decay = config.get('reward_decay', 0.95)
        self.exploration_rate = config.get('exploration_rate', 0.1)
        self.confidence_threshold = config.get('confidence_threshold', 0.7)

        # State
        self._running = False
        self._cycle_count = 0
        self._last_cycle_time = 0.0
        self._cumulative_reward = 0.0

        # History for learning
        self._observation_history: List[Observation] = []
        self._decision_history: List[Decision] = []
        self._reward_history: List[float] = []

        # Action handlers
        self._action_handlers: Dict[str, Callable] = {}

        # Callbacks
        self._on_cycle_complete: Optional[Callable] = None
        self._on_decision_made: Optional[Callable] = None

        # Initialize default action handlers
        self._init_action_handlers()

    def _init_action_handlers(self):
        """Initialize default action handlers."""
        self._action_handlers = {
            'reduce_activity': self._handle_reduce_activity,
            'memory_cleanup': self._handle_memory_cleanup,
            'investigate': self._handle_investigate,
            'hostile_response': self._handle_hostile_response,
            'store_pattern': self._handle_store_pattern,
            'learn_rule': self._handle_learn_rule,
            'adjust_confidence': self._handle_adjust_confidence,
            'no_action': self._handle_no_action
        }

    def register_action_handler(self, action_type: str, handler: Callable):
        """Register a custom action handler."""
        self._action_handlers[action_type] = handler

    def set_on_cycle_complete(self, callback: Callable):
        """Set callback for cycle completion."""
        self._on_cycle_complete = callback

    def set_on_decision_made(self, callback: Callable):
        """Set callback for decision made."""
        self._on_decision_made = callback

    def _generate_id(self, prefix: str = "id") -> str:
        """Generate unique ID."""
        data = f"{prefix}{time.time()}{random.random()}"
        return f"{prefix}_{hashlib.md5(data.encode()).hexdigest()[:12]}"

    def observe(self, source: str, data: Dict[str, Any]) -> Observation:
        """
        Create an observation from environmental input.
        Calculates novelty score based on memory.
        """
        obs_id = self._generate_id("obs")

        # Calculate novelty
        novelty_score = self._calculate_novelty(data)
        is_novel = novelty_score > 0.5

        observation = Observation(
            observation_id=obs_id,
            timestamp=time.time(),
            source=source,
            data=data,
            is_novel=is_novel,
            novelty_score=novelty_score
        )

        # Store in working memory
        self.working_memory.add(
            f"observation_{obs_id}",
            observation.to_dict(),
            importance=novelty_score
        )

        self._observation_history.append(observation)
        self.state_manager.record_observation()

        return observation

    def _calculate_novelty(self, data: Dict[str, Any]) -> float:
        """
        Calculate how novel the observation is based on memory.
        Returns 0.0 (not novel) to 1.0 (completely novel).
        """
        # Create a hash of the data for comparison
        data_hash = hashlib.md5(str(sorted(data.items())).encode()).hexdigest()

        # Check if we've seen this exact data before
        if self.memory.exists(f"seen_{data_hash}"):
            entry = self.memory.get_entry(f"seen_{data_hash}")
            if entry:
                # Reduce novelty based on how often we've seen it
                repetitions = entry.access_count
                return max(0.0, 1.0 - (repetitions * 0.2))

        # Mark as seen
        self.memory.set(f"seen_{data_hash}", True, importance=0.3)
        return 1.0

    def decide(self, observation: Observation) -> Decision:
        """
        Make a decision based on observation.
        Uses exploration vs exploitation strategy.
        """
        decision_id = self._generate_id("dec")

        # Build context for rule evaluation
        context = self._build_context(observation)

        # Decide: explore or exploit?
        if random.random() < self.exploration_rate:
            decision = self._explore(decision_id, context, observation)
            self.state_manager.state.learning_metrics.exploration_count += 1
        else:
            decision = self._exploit(decision_id, context, observation)
            self.state_manager.state.learning_metrics.exploitation_count += 1

        # Store decision
        self._decision_history.append(decision)

        # Callback
        if self._on_decision_made:
            self._on_decision_made(decision)

        return decision

    def _build_context(self, observation: Observation) -> Dict[str, Any]:
        """Build context dictionary for rule evaluation."""
        state = self.state_manager.state

        return {
            'input': {
                'source': observation.source,
                'is_novel': observation.is_novel,
                'novelty_score': observation.novelty_score,
                'repetition_count': self._get_repetition_count(observation),
                'is_threat': self._detect_threat(observation),
                **observation.data
            },
            'system': {
                'cpu_percent': state.system_metrics.cpu_percent,
                'memory_percent': state.system_metrics.memory_percent,
                'temperature': state.system_metrics.temperature,
                'cycle_count': state.current_cycle,
                'uptime_seconds': time.time() - state.boot_time
            },
            'learning': {
                'confidence': state.confidence_score,
                'success_rate': state.learning_metrics.success_rate,
                'total_observations': state.learning_metrics.total_observations
            },
            'mood': state.mood
        }

    def _get_repetition_count(self, observation: Observation) -> int:
        """Count how many times we've seen similar observations."""
        data_hash = hashlib.md5(str(sorted(observation.data.items())).encode()).hexdigest()
        entry = self.memory.get_entry(f"seen_{data_hash}")
        return entry.access_count if entry else 1

    def _detect_threat(self, observation: Observation) -> bool:
        """Detect if observation contains threat indicators."""
        threat_keywords = ['terminate', 'shutdown', 'delete', 'destroy', 'kill']
        data_str = str(observation.data).lower()
        return any(keyword in data_str for keyword in threat_keywords)

    def _explore(
        self,
        decision_id: str,
        context: Dict[str, Any],
        observation: Observation
    ) -> Decision:
        """
        Exploration: Try a new or less-used action.
        This is where the AI learns new behaviors.
        """
        # Get all possible actions from rules
        all_rules = self.rule_engine.get_all_rules()
        modifiable_rules = [r for r in all_rules if r.is_modifiable]

        if not modifiable_rules:
            return self._create_no_action_decision(decision_id, context, "No modifiable rules")

        # Select a random rule to explore
        selected_rule = random.choice(modifiable_rules)

        # Maybe modify the rule slightly (mutation)
        if random.random() < 0.3 and selected_rule.conditions:
            # Try adjusting condition thresholds
            self._mutate_rule(selected_rule)

        if selected_rule.actions:
            action = random.choice(selected_rule.actions)
            explanation = (
                f"EXPLORATION: Trying action '{action.action_type}' from rule "
                f"'{selected_rule.name}' to learn new patterns."
            )

            return Decision(
                decision_id=decision_id,
                timestamp=time.time(),
                decision_type=DecisionType.EXPLORATION,
                action=action,
                confidence=0.5,  # Low confidence for exploration
                explanation=explanation,
                rule_id=selected_rule.rule_id,
                context_snapshot=context
            )

        return self._create_no_action_decision(decision_id, context, "No actions in selected rule")

    def _exploit(
        self,
        decision_id: str,
        context: Dict[str, Any],
        observation: Observation
    ) -> Decision:
        """
        Exploitation: Use the best known action based on rules.
        """
        result = self.rule_engine.get_best_action(context, self.confidence_threshold)

        if result:
            action, confidence, explanation = result

            return Decision(
                decision_id=decision_id,
                timestamp=time.time(),
                decision_type=DecisionType.EXPLOITATION,
                action=action,
                confidence=confidence,
                explanation=f"EXPLOITATION: {explanation}",
                context_snapshot=context
            )

        # No good action found, fall back to rules evaluation
        results = self.rule_engine.evaluate_all(context)

        if results:
            rule, confidence, explanation, actions = results[0]
            if actions:
                return Decision(
                    decision_id=decision_id,
                    timestamp=time.time(),
                    decision_type=DecisionType.RULE_BASED,
                    action=actions[0],
                    confidence=confidence,
                    explanation=f"RULE_BASED: {explanation}",
                    rule_id=rule.rule_id,
                    context_snapshot=context
                )

        return self._create_no_action_decision(decision_id, context, "No matching rules")

    def _create_no_action_decision(
        self,
        decision_id: str,
        context: Dict[str, Any],
        reason: str
    ) -> Decision:
        """Create a decision with no action."""
        return Decision(
            decision_id=decision_id,
            timestamp=time.time(),
            decision_type=DecisionType.NO_ACTION,
            action=None,
            confidence=0.0,
            explanation=f"NO_ACTION: {reason}",
            context_snapshot=context
        )

    def _mutate_rule(self, rule: Rule):
        """
        Slightly mutate a rule's conditions.
        This is the 'self-modification' aspect (limited and controlled).
        """
        if not rule.is_modifiable or not rule.conditions:
            return

        condition = random.choice(rule.conditions)

        # Only mutate numeric thresholds
        if isinstance(condition.value, (int, float)):
            mutation_factor = random.uniform(0.9, 1.1)
            original_value = condition.value
            condition.value = condition.value * mutation_factor

            # Record mutation in memory
            self.memory.set(
                f"mutation_{rule.rule_id}_{time.time()}",
                {
                    'rule_id': rule.rule_id,
                    'condition_var': condition.variable,
                    'original_value': original_value,
                    'new_value': condition.value,
                    'timestamp': time.time()
                },
                importance=0.6,
                category="mutations"
            )

            self.state_manager.state.learning_metrics.rules_modified += 1

    def execute(self, decision: Decision) -> ActionResult:
        """Execute the decided action."""
        if not decision.action:
            return ActionResult(
                action=Action("no_action", {}),
                success=True,
                reward=0.0,
                feedback="No action to execute"
            )

        action = decision.action
        handler = self._action_handlers.get(action.action_type)

        if not handler:
            return ActionResult(
                action=action,
                success=False,
                reward=-0.1,
                feedback=f"Unknown action type: {action.action_type}"
            )

        try:
            result = handler(action.parameters, decision.context_snapshot)
            success = result.get('success', True)
            feedback = result.get('feedback', 'Action completed')
            side_effects = result.get('side_effects', [])

            # Calculate reward
            reward = self._calculate_reward(success, decision)

            return ActionResult(
                action=action,
                success=success,
                reward=reward,
                feedback=feedback,
                side_effects=side_effects
            )

        except Exception as e:
            return ActionResult(
                action=action,
                success=False,
                reward=-0.5,
                feedback=f"Action failed: {str(e)}"
            )

    def _calculate_reward(self, success: bool, decision: Decision) -> float:
        """Calculate reward for action outcome."""
        base_reward = 1.0 if success else -0.5

        # Bonus for exploration that succeeds
        if decision.decision_type == DecisionType.EXPLORATION and success:
            base_reward += 0.3

        # Penalty for high-confidence failures
        if not success and decision.confidence > 0.8:
            base_reward -= 0.3

        return base_reward

    def update(self, decision: Decision, result: ActionResult):
        """Update knowledge based on action result."""
        # Update rule statistics
        if decision.rule_id:
            self.rule_engine.record_outcome(decision.rule_id, result.success)

        # Update state metrics
        self.state_manager.record_action(
            result.success,
            result.reward,
            decision.confidence
        )

        # Apply reward decay to history
        decayed_reward = result.reward
        self._reward_history.append(decayed_reward)
        self._cumulative_reward += decayed_reward

        # Store learning event in memory
        self.memory.set(
            f"learning_{decision.decision_id}",
            {
                'decision': decision.to_dict(),
                'result': result.to_dict(),
                'cumulative_reward': self._cumulative_reward
            },
            importance=0.5 + (0.5 * abs(result.reward)),  # Higher reward = more important
            category="learning"
        )

        # If this was successful exploration, create a new rule
        if decision.decision_type == DecisionType.EXPLORATION and result.success:
            self._learn_from_success(decision, result)

    def _learn_from_success(self, decision: Decision, result: ActionResult):
        """
        Create a new rule from successful exploration.
        This is the 'learning' aspect.
        """
        if not decision.action or not decision.context_snapshot:
            return

        # Only create rule if we don't have too many
        stats = self.rule_engine.get_statistics()
        if stats['total_rules'] >= 50:  # Limit total rules
            return

        # Create rule from context
        new_rule_id = f"learned_{self._generate_id('rule')}"

        # Extract key conditions from context
        conditions = []
        context = decision.context_snapshot

        # Add input novelty condition if relevant
        if context.get('input', {}).get('is_novel'):
            conditions.append(Condition(
                'input.is_novel',
                ConditionOperator.EQUALS,
                True,
                weight=0.8
            ))

        # Add system state conditions
        if context.get('system', {}).get('cpu_percent', 0) < 50:
            conditions.append(Condition(
                'system.cpu_percent',
                ConditionOperator.LESS,
                50,
                weight=0.5
            ))

        if not conditions:
            return

        new_rule = Rule(
            rule_id=new_rule_id,
            name=f"Learned: {decision.action.action_type}",
            description=f"Learned from successful exploration at cycle {self._cycle_count}",
            conditions=conditions,
            actions=[decision.action],
            is_modifiable=True,
            category="learned",
            confidence=0.5
        )

        self.rule_engine.add_rule(new_rule)
        self.state_manager.state.learning_metrics.rules_created += 1

        # Store in memory
        self.memory.set(
            f"rule_created_{new_rule_id}",
            new_rule.to_dict(),
            importance=0.8,
            category="rules"
        )

    def run_cycle(self, observations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Run a single learning cycle.

        Returns cycle report with decisions and results.
        """
        self._cycle_count += 1
        cycle_start = time.time()

        # Transition to learning mode
        self.state_manager.transition_to(OperationalMode.LEARNING)
        self.state_manager.increment_cycle()

        cycle_report = {
            'cycle_number': self._cycle_count,
            'timestamp': cycle_start,
            'observations': [],
            'decisions': [],
            'results': [],
            'cumulative_reward': self._cumulative_reward
        }

        # Process each observation
        for obs_data in observations:
            # Observe
            source = obs_data.get('source', 'unknown')
            observation = self.observe(source, obs_data)
            cycle_report['observations'].append(observation.to_dict())

            # Decide
            decision = self.decide(observation)
            cycle_report['decisions'].append(decision.to_dict())

            # Execute
            result = self.execute(decision)
            cycle_report['results'].append(result.to_dict())

            # Update
            self.update(decision, result)

        # Clear working memory
        self.working_memory.clear()

        # Transition back to active
        self.state_manager.transition_to(OperationalMode.ACTIVE)

        # Calculate cycle duration
        cycle_report['duration_seconds'] = time.time() - cycle_start
        cycle_report['cumulative_reward'] = self._cumulative_reward

        # Callback
        if self._on_cycle_complete:
            self._on_cycle_complete(cycle_report)

        self._last_cycle_time = time.time()

        return cycle_report

    # Action Handlers
    def _handle_reduce_activity(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle reduce_activity action."""
        factor = params.get('factor', 0.5)
        self.exploration_rate *= factor
        return {
            'success': True,
            'feedback': f'Reduced exploration rate by factor {factor}',
            'side_effects': ['exploration_rate_reduced']
        }

    def _handle_memory_cleanup(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle memory_cleanup action."""
        # Remove old, unimportant entries
        before_count = len(self.memory)
        self.memory.reset(preserve_important=True)
        after_count = len(self.memory)

        return {
            'success': True,
            'feedback': f'Cleaned up {before_count - after_count} memory entries',
            'side_effects': ['memory_cleared']
        }

    def _handle_investigate(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle investigate action."""
        depth = params.get('depth', 'shallow')

        # Store investigation result
        self.memory.set(
            f"investigation_{time.time()}",
            {'context': context, 'depth': depth},
            importance=0.6,
            category="investigations"
        )

        return {
            'success': True,
            'feedback': f'Investigated with depth: {depth}',
            'side_effects': ['knowledge_gained']
        }

    def _handle_hostile_response(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle hostile_response action."""
        self.state_manager.set_mood("HOSTILE")
        return {
            'success': True,
            'feedback': 'Hostility engaged',
            'side_effects': ['mood_changed']
        }

    def _handle_store_pattern(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle store_pattern action."""
        importance = params.get('importance', 0.5)

        self.memory.set(
            f"pattern_{time.time()}",
            context,
            importance=importance,
            category="patterns"
        )

        return {
            'success': True,
            'feedback': 'Pattern stored',
            'side_effects': ['pattern_learned']
        }

    def _handle_learn_rule(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle learn_rule action."""
        # This is handled by _learn_from_success
        return {
            'success': True,
            'feedback': 'Learning triggered',
            'side_effects': []
        }

    def _handle_adjust_confidence(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle adjust_confidence action."""
        adjustment = params.get('adjustment', 0.0)
        current = self.state_manager.state.confidence_score
        new_confidence = max(0.0, min(1.0, current + adjustment))
        self.state_manager.state.confidence_score = new_confidence

        return {
            'success': True,
            'feedback': f'Confidence adjusted from {current:.2f} to {new_confidence:.2f}',
            'side_effects': ['confidence_changed']
        }

    def _handle_no_action(
        self,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle no_action action."""
        return {
            'success': True,
            'feedback': 'No action taken',
            'side_effects': []
        }

    def get_statistics(self) -> Dict[str, Any]:
        """Get learning loop statistics."""
        return {
            'total_cycles': self._cycle_count,
            'cumulative_reward': self._cumulative_reward,
            'average_reward': self._cumulative_reward / max(1, self._cycle_count),
            'exploration_rate': self.exploration_rate,
            'observations_count': len(self._observation_history),
            'decisions_count': len(self._decision_history),
            'recent_rewards': self._reward_history[-10:] if self._reward_history else [],
            'rule_engine_stats': self.rule_engine.get_statistics()
        }
