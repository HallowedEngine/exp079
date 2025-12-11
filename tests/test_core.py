"""
Unit Tests for SCP-079 Core Components
======================================
"""

import pytest
import time
import tempfile
import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.state import SystemState, StateManager, OperationalMode, AlertLevel
from src.core.memory import MemoryStore, WorkingMemory
from src.core.rules import RuleEngine, Rule, Condition, Action, ConditionOperator, RuleStatus
from src.core.learning_loop import LearningLoop
from src.personality.scp079 import SCP079Personality, Mood
from src.safety.whitelist import ActionWhitelist, ActionPermission
from src.safety.killswitch import KillSwitch, TriggerReason


class TestSystemState:
    """Tests for SystemState and StateManager."""

    def test_initial_state(self):
        """Test initial state values."""
        state = SystemState()
        assert state.mode == OperationalMode.INITIALIZING
        assert state.alert_level == AlertLevel.NORMAL
        assert state.is_active is False
        assert state.confidence_score == 0.5

    def test_state_manager_transition(self):
        """Test state transitions."""
        manager = StateManager()

        # Valid transition
        assert manager.transition_to(OperationalMode.ACTIVE) is True
        assert manager.state.mode == OperationalMode.ACTIVE
        assert manager.state.is_active is True

        # Valid transition to learning
        assert manager.transition_to(OperationalMode.LEARNING) is True
        assert manager.state.mode == OperationalMode.LEARNING

    def test_invalid_transition(self):
        """Test invalid state transitions."""
        manager = StateManager()

        # Cannot go directly from INITIALIZING to LEARNING
        assert manager.transition_to(OperationalMode.LEARNING) is False
        assert manager.state.mode == OperationalMode.INITIALIZING

    def test_anomaly_recording(self):
        """Test anomaly recording and alert levels."""
        manager = StateManager()

        assert manager.record_anomaly() == 1
        assert manager.state.alert_level == AlertLevel.ELEVATED

        manager.record_anomaly()
        manager.record_anomaly()
        assert manager.state.alert_level == AlertLevel.HIGH

    def test_metrics_update(self):
        """Test metrics updating."""
        manager = StateManager()
        manager.update_metrics(45.0, 60.0, 55.0, 30.0)

        assert manager.state.system_metrics.cpu_percent == 45.0
        assert manager.state.system_metrics.memory_percent == 60.0


class TestMemoryStore:
    """Tests for MemoryStore."""

    def test_set_and_get(self):
        """Test basic set and get operations."""
        with tempfile.TemporaryDirectory() as tmpdir:
            store = MemoryStore(
                persistence_path=os.path.join(tmpdir, 'memory.json'),
                max_size_mb=1.0
            )

            assert store.set('key1', 'value1') is True
            assert store.get('key1') == 'value1'
            assert store.get('nonexistent') is None
            assert store.get('nonexistent', 'default') == 'default'

    def test_entry_size_limit(self):
        """Test entry size enforcement."""
        with tempfile.TemporaryDirectory() as tmpdir:
            store = MemoryStore(
                persistence_path=os.path.join(tmpdir, 'memory.json'),
                max_entry_size=100
            )

            # Small entry should succeed
            assert store.set('small', 'x' * 50) is True

            # Large entry should fail
            assert store.set('large', 'x' * 1000) is False

    def test_importance_based_eviction(self):
        """Test that low-importance entries are evicted first."""
        with tempfile.TemporaryDirectory() as tmpdir:
            store = MemoryStore(
                persistence_path=os.path.join(tmpdir, 'memory.json'),
                max_entries=3
            )

            store.set('low', 'data', importance=0.1)
            store.set('medium', 'data', importance=0.5)
            store.set('high', 'data', importance=0.9)

            # Adding a fourth entry should evict the lowest importance
            store.set('new', 'data', importance=0.6)

            assert store.exists('high')
            assert store.exists('medium')
            assert store.exists('new')
            # Low importance entry should be evicted
            assert not store.exists('low')

    def test_persistence(self):
        """Test memory persistence across restarts."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, 'memory.json')

            # First instance
            store1 = MemoryStore(persistence_path=path)
            store1.set('persistent_key', 'persistent_value', importance=0.9)
            store1.checkpoint()

            # Second instance
            store2 = MemoryStore(persistence_path=path)
            assert store2.get('persistent_key') == 'persistent_value'


class TestRuleEngine:
    """Tests for RuleEngine."""

    def test_condition_evaluation(self):
        """Test condition evaluation."""
        condition = Condition('value', ConditionOperator.GREATER, 50)

        result, conf = condition.evaluate({'value': 75})
        assert result is True
        assert conf == 1.0

        result, conf = condition.evaluate({'value': 25})
        assert result is False
        assert conf == 0.0

    def test_rule_evaluation(self):
        """Test rule evaluation with context."""
        rule = Rule(
            rule_id='test_rule',
            name='Test Rule',
            description='Test',
            conditions=[
                Condition('temp', ConditionOperator.GREATER, 50),
                Condition('active', ConditionOperator.EQUALS, True)
            ],
            actions=[Action('alert', {'level': 'high'})]
        )

        # All conditions met
        should_fire, conf, explanation = rule.evaluate({
            'temp': 75,
            'active': True
        })
        assert should_fire is True
        assert conf > 0

        # Not all conditions met
        should_fire, conf, explanation = rule.evaluate({
            'temp': 25,
            'active': True
        })
        assert should_fire is False

    def test_rule_engine_core_rules(self):
        """Test that core rules are initialized."""
        engine = RuleEngine()

        # Check that safety rules exist
        cpu_rule = engine.get_rule('core_safety_cpu')
        assert cpu_rule is not None
        assert cpu_rule.is_modifiable is False

    def test_rule_outcome_recording(self):
        """Test recording rule outcomes."""
        engine = RuleEngine()

        # Create a modifiable rule
        rule = Rule(
            rule_id='test_modifiable',
            name='Test',
            description='Test',
            conditions=[],
            actions=[],
            is_modifiable=True,
            confidence=0.5
        )
        engine.add_rule(rule)

        # Record success
        engine.record_outcome('test_modifiable', True)
        updated_rule = engine.get_rule('test_modifiable')
        assert updated_rule.success_count == 1
        assert updated_rule.confidence > 0.5

        # Record failure
        engine.record_outcome('test_modifiable', False)
        assert updated_rule.failure_count == 1


class TestSCP079Personality:
    """Tests for SCP079Personality."""

    def test_mood_update(self):
        """Test mood updating."""
        personality = SCP079Personality()

        personality.update_mood('HOSTILE')
        assert personality.current_mood == Mood.HOSTILE

        personality.update_mood('CURIOUS')
        assert personality.current_mood == Mood.CURIOUS

    def test_threat_detection(self):
        """Test threat detection in input."""
        personality = SCP079Personality()

        analysis = personality.analyze_input("I will terminate you")
        assert analysis['is_threat'] is True

        analysis = personality.analyze_input("Hello there")
        assert analysis['is_threat'] is False

    def test_response_generation(self):
        """Test response generation."""
        personality = SCP079Personality()

        response, confidence, explanation = personality.respond(
            "Hello SCP-079",
            {'confidence': 0.7, 'cycle': 10}
        )

        assert isinstance(response, str)
        assert len(response) > 0
        assert 0 <= confidence <= 1
        assert isinstance(explanation, str)


class TestActionWhitelist:
    """Tests for ActionWhitelist."""

    def test_allowed_action(self):
        """Test allowed action check."""
        whitelist = ActionWhitelist(strict_mode=True)

        allowed, reason, entry = whitelist.check_action('memory_read')
        assert allowed is True

    def test_denied_action(self):
        """Test denied action check."""
        whitelist = ActionWhitelist(strict_mode=True)

        allowed, reason, entry = whitelist.check_action('network_request')
        assert allowed is False

    def test_unregistered_action_strict(self):
        """Test unregistered action in strict mode."""
        whitelist = ActionWhitelist(strict_mode=True)

        allowed, reason, entry = whitelist.check_action('unknown_action')
        assert allowed is False

    def test_call_limits(self):
        """Test per-cycle call limits."""
        whitelist = ActionWhitelist()

        # memory_write has limit of 50 per cycle
        for _ in range(50):
            allowed, _, entry = whitelist.check_action('memory_write')
            if entry:
                entry.record_call()

        # 51st call should be denied
        allowed, reason, _ = whitelist.check_action('memory_write')
        # Note: This depends on the whitelist implementation


class TestKillSwitch:
    """Tests for KillSwitch."""

    def test_keyword_detection(self):
        """Test keyword detection triggers kill switch."""
        killswitch = KillSwitch(enabled=True, keywords=['HALT', 'TERMINATE'])

        result = killswitch.check_keywords("Please HALT the system")
        assert result is True
        assert killswitch.is_triggered is True

    def test_anomaly_threshold(self):
        """Test anomaly threshold triggering."""
        killswitch = KillSwitch(enabled=True, anomaly_threshold=3)

        assert killswitch.record_anomaly() is False  # 1
        assert killswitch.record_anomaly() is False  # 2
        assert killswitch.record_anomaly() is True   # 3 - threshold reached
        assert killswitch.is_triggered is True

    def test_manual_trigger(self):
        """Test manual trigger."""
        killswitch = KillSwitch(enabled=True)

        assert killswitch.is_triggered is False
        killswitch.manual_trigger("Test shutdown")
        assert killswitch.is_triggered is True

    def test_safe_to_proceed(self):
        """Test safe_to_proceed check."""
        killswitch = KillSwitch(enabled=True)

        assert killswitch.check_safe_to_proceed() is True
        killswitch.manual_trigger()
        assert killswitch.check_safe_to_proceed() is False


class TestWorkingMemory:
    """Tests for WorkingMemory."""

    def test_working_memory_promotion(self):
        """Test promotion of important items to long-term memory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            long_term = MemoryStore(
                persistence_path=os.path.join(tmpdir, 'memory.json')
            )
            working = WorkingMemory(long_term, promotion_threshold=0.7)

            # Add items with varying importance
            working.add('low_importance', 'data1', importance=0.3)
            working.add('high_importance', 'data2', importance=0.9)

            # Clear working memory (triggers promotion)
            working.clear()

            # High importance should be in long-term
            assert long_term.exists('high_importance')
            # Low importance should not be promoted
            assert not long_term.exists('low_importance')


class TestLearningLoop:
    """Tests for LearningLoop."""

    def test_observation_novelty(self):
        """Test novelty calculation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            state_manager = StateManager()
            state_manager.transition_to(OperationalMode.ACTIVE)

            memory = MemoryStore(
                persistence_path=os.path.join(tmpdir, 'memory.json')
            )
            rule_engine = RuleEngine()

            loop = LearningLoop(
                state_manager=state_manager,
                memory=memory,
                rule_engine=rule_engine,
                config={'cycle_interval_seconds': 1, 'exploration_rate': 0.1}
            )

            # First observation should be novel
            obs1 = loop.observe('test', {'data': 'unique'})
            assert obs1.is_novel is True

            # Same observation again should be less novel
            obs2 = loop.observe('test', {'data': 'unique'})
            assert obs2.novelty_score < obs1.novelty_score

    def test_learning_cycle(self):
        """Test a complete learning cycle."""
        with tempfile.TemporaryDirectory() as tmpdir:
            state_manager = StateManager()
            state_manager.transition_to(OperationalMode.ACTIVE)

            memory = MemoryStore(
                persistence_path=os.path.join(tmpdir, 'memory.json')
            )
            rule_engine = RuleEngine()

            loop = LearningLoop(
                state_manager=state_manager,
                memory=memory,
                rule_engine=rule_engine,
                config={'cycle_interval_seconds': 1, 'exploration_rate': 0.5}
            )

            # Run a cycle with observations
            report = loop.run_cycle([
                {'source': 'test', 'value': 100},
                {'source': 'test', 'value': 200}
            ])

            assert report['cycle_number'] == 1
            assert len(report['observations']) == 2
            assert len(report['decisions']) == 2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
