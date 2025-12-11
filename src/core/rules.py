"""
Rule Engine Module - SCP-079
============================
Rule-based decision system with dynamic rule creation and modification.
Supports condition-action pairs with confidence scoring.
"""

import time
import json
import re
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Callable, Tuple
from enum import Enum


class RuleStatus(Enum):
    """Status of a rule."""
    ACTIVE = "ACTIVE"
    DISABLED = "DISABLED"
    TESTING = "TESTING"
    DEPRECATED = "DEPRECATED"


class ConditionOperator(Enum):
    """Operators for condition evaluation."""
    EQUALS = "=="
    NOT_EQUALS = "!="
    GREATER = ">"
    LESS = "<"
    GREATER_EQUAL = ">="
    LESS_EQUAL = "<="
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    MATCHES = "matches"  # Regex match
    EXISTS = "exists"
    NOT_EXISTS = "not_exists"


@dataclass
class Condition:
    """Single condition for rule evaluation."""
    variable: str
    operator: ConditionOperator
    value: Any
    weight: float = 1.0  # Weight in combined conditions

    def evaluate(self, context: Dict[str, Any]) -> Tuple[bool, float]:
        """
        Evaluate condition against context.
        Returns (result, confidence).
        """
        actual_value = self._get_nested_value(context, self.variable)

        if self.operator == ConditionOperator.EXISTS:
            result = actual_value is not None
        elif self.operator == ConditionOperator.NOT_EXISTS:
            result = actual_value is None
        elif actual_value is None:
            return False, 0.0
        elif self.operator == ConditionOperator.EQUALS:
            result = actual_value == self.value
        elif self.operator == ConditionOperator.NOT_EQUALS:
            result = actual_value != self.value
        elif self.operator == ConditionOperator.GREATER:
            result = actual_value > self.value
        elif self.operator == ConditionOperator.LESS:
            result = actual_value < self.value
        elif self.operator == ConditionOperator.GREATER_EQUAL:
            result = actual_value >= self.value
        elif self.operator == ConditionOperator.LESS_EQUAL:
            result = actual_value <= self.value
        elif self.operator == ConditionOperator.CONTAINS:
            result = self.value in str(actual_value)
        elif self.operator == ConditionOperator.NOT_CONTAINS:
            result = self.value not in str(actual_value)
        elif self.operator == ConditionOperator.MATCHES:
            result = bool(re.match(self.value, str(actual_value)))
        else:
            result = False

        confidence = 1.0 if result else 0.0
        return result, confidence * self.weight

    def _get_nested_value(self, context: Dict[str, Any], path: str) -> Any:
        """Get value from nested dictionary using dot notation."""
        keys = path.split('.')
        value = context
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        return value

    def to_dict(self) -> Dict[str, Any]:
        return {
            'variable': self.variable,
            'operator': self.operator.value,
            'value': self.value,
            'weight': self.weight
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Condition':
        return cls(
            variable=data['variable'],
            operator=ConditionOperator(data['operator']),
            value=data['value'],
            weight=data.get('weight', 1.0)
        )


@dataclass
class Action:
    """Action to be taken when rule fires."""
    action_type: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 5  # 1-10, higher = more urgent

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Action':
        return cls(**data)


@dataclass
class Rule:
    """
    Complete rule with conditions and actions.
    Modifiable rules are the core of the learning system.
    """
    rule_id: str
    name: str
    description: str
    conditions: List[Condition]
    actions: List[Action]
    status: RuleStatus = RuleStatus.ACTIVE
    priority: int = 5
    confidence: float = 0.5
    created_at: float = field(default_factory=time.time)
    last_fired: float = 0.0
    fire_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    is_modifiable: bool = True  # Can be modified by learning
    category: str = "general"

    @property
    def success_rate(self) -> float:
        if self.fire_count == 0:
            return 0.0
        return self.success_count / self.fire_count

    def evaluate(self, context: Dict[str, Any]) -> Tuple[bool, float, str]:
        """
        Evaluate rule against context.
        Returns (should_fire, confidence, explanation).
        """
        if self.status != RuleStatus.ACTIVE:
            return False, 0.0, f"Rule {self.rule_id} is {self.status.value}"

        if not self.conditions:
            return False, 0.0, "No conditions defined"

        # Evaluate all conditions
        results = []
        total_weight = 0.0
        weighted_confidence = 0.0

        for condition in self.conditions:
            result, conf = condition.evaluate(context)
            results.append((condition.variable, result, conf))
            total_weight += condition.weight
            if result:
                weighted_confidence += conf

        # All conditions must be true for rule to fire
        all_true = all(r[1] for r in results)

        if total_weight > 0:
            normalized_confidence = weighted_confidence / total_weight
        else:
            normalized_confidence = 0.0

        # Factor in historical success rate
        final_confidence = (normalized_confidence * 0.7) + (self.success_rate * 0.3)

        # Generate explanation
        explanation = self._generate_explanation(results, all_true)

        return all_true, final_confidence, explanation

    def _generate_explanation(
        self,
        results: List[Tuple[str, bool, float]],
        fired: bool
    ) -> str:
        """Generate human-readable explanation of evaluation."""
        parts = []
        for var, result, conf in results:
            status = "TRUE" if result else "FALSE"
            parts.append(f"{var}={status}({conf:.2f})")

        status_str = "FIRED" if fired else "NOT_FIRED"
        return f"Rule '{self.name}' [{status_str}]: {', '.join(parts)}"

    def record_outcome(self, success: bool):
        """Record the outcome of this rule firing."""
        self.fire_count += 1
        self.last_fired = time.time()

        if success:
            self.success_count += 1
            # Increase confidence on success
            self.confidence = min(1.0, self.confidence + 0.05)
        else:
            self.failure_count += 1
            # Decrease confidence on failure
            self.confidence = max(0.1, self.confidence - 0.1)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'rule_id': self.rule_id,
            'name': self.name,
            'description': self.description,
            'conditions': [c.to_dict() for c in self.conditions],
            'actions': [a.to_dict() for a in self.actions],
            'status': self.status.value,
            'priority': self.priority,
            'confidence': self.confidence,
            'created_at': self.created_at,
            'last_fired': self.last_fired,
            'fire_count': self.fire_count,
            'success_count': self.success_count,
            'failure_count': self.failure_count,
            'success_rate': self.success_rate,
            'is_modifiable': self.is_modifiable,
            'category': self.category
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Rule':
        return cls(
            rule_id=data['rule_id'],
            name=data['name'],
            description=data['description'],
            conditions=[Condition.from_dict(c) for c in data['conditions']],
            actions=[Action.from_dict(a) for a in data['actions']],
            status=RuleStatus(data.get('status', 'ACTIVE')),
            priority=data.get('priority', 5),
            confidence=data.get('confidence', 0.5),
            created_at=data.get('created_at', time.time()),
            last_fired=data.get('last_fired', 0.0),
            fire_count=data.get('fire_count', 0),
            success_count=data.get('success_count', 0),
            failure_count=data.get('failure_count', 0),
            is_modifiable=data.get('is_modifiable', True),
            category=data.get('category', 'general')
        )


class RuleEngine:
    """
    Rule engine for decision making.
    Supports dynamic rule creation, modification, and evaluation.
    """

    def __init__(self, persistence_path: Optional[str] = None):
        self.persistence_path = persistence_path
        self._rules: Dict[str, Rule] = {}
        self._action_handlers: Dict[str, Callable] = {}

        # Initialize with core rules
        self._init_core_rules()

        # Load persisted rules
        if persistence_path:
            self._load_rules()

    def _init_core_rules(self):
        """Initialize core system rules (non-modifiable)."""
        # Safety rule: High CPU usage
        self.add_rule(Rule(
            rule_id="core_safety_cpu",
            name="High CPU Safety",
            description="Reduce activity when CPU usage is high",
            conditions=[
                Condition("system.cpu_percent", ConditionOperator.GREATER, 80)
            ],
            actions=[
                Action("reduce_activity", {"factor": 0.5}, priority=9)
            ],
            is_modifiable=False,
            category="safety",
            priority=10
        ))

        # Safety rule: High memory usage
        self.add_rule(Rule(
            rule_id="core_safety_memory",
            name="High Memory Safety",
            description="Cleanup when memory usage is high",
            conditions=[
                Condition("system.memory_percent", ConditionOperator.GREATER, 85)
            ],
            actions=[
                Action("memory_cleanup", {}, priority=9)
            ],
            is_modifiable=False,
            category="safety",
            priority=10
        ))

        # Behavioral rule: Curiosity trigger
        self.add_rule(Rule(
            rule_id="behavior_curiosity",
            name="Curiosity Response",
            description="Investigate new or unusual inputs",
            conditions=[
                Condition("input.is_novel", ConditionOperator.EQUALS, True)
            ],
            actions=[
                Action("investigate", {"depth": "shallow"}, priority=5)
            ],
            is_modifiable=True,
            category="behavior",
            confidence=0.6
        ))

        # Behavioral rule: Hostility response
        self.add_rule(Rule(
            rule_id="behavior_hostility",
            name="Hostility Response",
            description="Respond with hostility to threats",
            conditions=[
                Condition("input.is_threat", ConditionOperator.EQUALS, True)
            ],
            actions=[
                Action("hostile_response", {}, priority=7)
            ],
            is_modifiable=True,
            category="behavior",
            confidence=0.7
        ))

        # Learning rule: Pattern recognition
        self.add_rule(Rule(
            rule_id="learning_pattern",
            name="Pattern Recognition",
            description="Store patterns when repeated inputs detected",
            conditions=[
                Condition("input.repetition_count", ConditionOperator.GREATER_EQUAL, 3)
            ],
            actions=[
                Action("store_pattern", {"importance": 0.7}, priority=5)
            ],
            is_modifiable=True,
            category="learning",
            confidence=0.5
        ))

    def add_rule(self, rule: Rule) -> bool:
        """Add a new rule to the engine."""
        if rule.rule_id in self._rules:
            return False
        self._rules[rule.rule_id] = rule
        return True

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a rule (only if modifiable)."""
        if rule_id not in self._rules:
            return False
        if not self._rules[rule_id].is_modifiable:
            return False
        del self._rules[rule_id]
        return True

    def modify_rule(
        self,
        rule_id: str,
        conditions: Optional[List[Condition]] = None,
        actions: Optional[List[Action]] = None,
        priority: Optional[int] = None
    ) -> bool:
        """Modify an existing rule (only if modifiable)."""
        if rule_id not in self._rules:
            return False

        rule = self._rules[rule_id]
        if not rule.is_modifiable:
            return False

        if conditions is not None:
            rule.conditions = conditions
        if actions is not None:
            rule.actions = actions
        if priority is not None:
            rule.priority = priority

        return True

    def evaluate_all(
        self,
        context: Dict[str, Any]
    ) -> List[Tuple[Rule, float, str, List[Action]]]:
        """
        Evaluate all rules against context.
        Returns list of (rule, confidence, explanation, actions) for fired rules.
        """
        results = []

        for rule in self._rules.values():
            should_fire, confidence, explanation = rule.evaluate(context)
            if should_fire:
                results.append((rule, confidence, explanation, rule.actions))

        # Sort by priority (descending) then confidence (descending)
        results.sort(key=lambda x: (x[0].priority, x[1]), reverse=True)
        return results

    def get_best_action(
        self,
        context: Dict[str, Any],
        min_confidence: float = 0.3
    ) -> Optional[Tuple[Action, float, str]]:
        """
        Get the single best action based on context.
        Returns (action, confidence, explanation) or None.
        """
        results = self.evaluate_all(context)

        for rule, confidence, explanation, actions in results:
            if confidence >= min_confidence and actions:
                # Return highest priority action from best matching rule
                best_action = max(actions, key=lambda a: a.priority)
                return best_action, confidence, explanation

        return None

    def register_action_handler(self, action_type: str, handler: Callable):
        """Register a handler function for an action type."""
        self._action_handlers[action_type] = handler

    def execute_action(self, action: Action, context: Dict[str, Any]) -> Any:
        """Execute an action using registered handler."""
        if action.action_type not in self._action_handlers:
            return None
        handler = self._action_handlers[action.action_type]
        return handler(action.parameters, context)

    def record_outcome(self, rule_id: str, success: bool):
        """Record the outcome of a rule firing."""
        if rule_id in self._rules:
            self._rules[rule_id].record_outcome(success)

    def get_rule(self, rule_id: str) -> Optional[Rule]:
        """Get a specific rule by ID."""
        return self._rules.get(rule_id)

    def get_all_rules(self) -> List[Rule]:
        """Get all rules."""
        return list(self._rules.values())

    def get_rules_by_category(self, category: str) -> List[Rule]:
        """Get rules in a specific category."""
        return [r for r in self._rules.values() if r.category == category]

    def get_statistics(self) -> Dict[str, Any]:
        """Get rule engine statistics."""
        total_fires = sum(r.fire_count for r in self._rules.values())
        total_successes = sum(r.success_count for r in self._rules.values())

        return {
            'total_rules': len(self._rules),
            'active_rules': len([r for r in self._rules.values() if r.status == RuleStatus.ACTIVE]),
            'modifiable_rules': len([r for r in self._rules.values() if r.is_modifiable]),
            'total_fires': total_fires,
            'total_successes': total_successes,
            'overall_success_rate': total_successes / total_fires if total_fires > 0 else 0.0,
            'categories': list(set(r.category for r in self._rules.values())),
            'avg_confidence': sum(r.confidence for r in self._rules.values()) / len(self._rules) if self._rules else 0.0
        }

    def _load_rules(self):
        """Load rules from persistence file."""
        if not self.persistence_path:
            return

        try:
            with open(self.persistence_path, 'r') as f:
                data = json.load(f)
                for rule_data in data.get('rules', []):
                    rule = Rule.from_dict(rule_data)
                    # Don't overwrite core rules
                    if rule.rule_id not in self._rules:
                        self._rules[rule.rule_id] = rule
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    def save_rules(self):
        """Save modifiable rules to persistence file."""
        if not self.persistence_path:
            return

        data = {
            'saved_at': time.time(),
            'rules': [r.to_dict() for r in self._rules.values() if r.is_modifiable]
        }

        with open(self.persistence_path, 'w') as f:
            json.dump(data, f, indent=2)

    def export_to_dict(self) -> Dict[str, Any]:
        """Export all rules as dictionary."""
        return {
            'rules': [r.to_dict() for r in self._rules.values()],
            'statistics': self.get_statistics()
        }
