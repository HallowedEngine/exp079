"""
Action Whitelist Module - SCP-079
=================================
Implements action whitelisting to control what actions
the AI system is allowed to perform.
"""

import time
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Set
from enum import Enum


class ActionCategory(Enum):
    """Categories of actions."""
    MEMORY = "MEMORY"           # Memory operations
    LEARNING = "LEARNING"       # Learning operations
    RULE = "RULE"               # Rule modifications
    SYSTEM = "SYSTEM"           # System operations
    COMMUNICATION = "COMMUNICATION"  # Output/responses
    FILE = "FILE"               # File operations
    INTERNAL = "INTERNAL"       # Internal state changes


class ActionPermission(Enum):
    """Permission levels for actions."""
    ALLOWED = "ALLOWED"
    RESTRICTED = "RESTRICTED"   # Requires additional checks
    DENIED = "DENIED"
    REQUIRES_CONFIRMATION = "REQUIRES_CONFIRMATION"


@dataclass
class WhitelistEntry:
    """Single whitelist entry for an action."""
    action_type: str
    category: ActionCategory
    permission: ActionPermission
    description: str
    max_calls_per_cycle: int = -1  # -1 = unlimited
    max_calls_per_session: int = -1
    requires_min_confidence: float = 0.0
    allowed_parameters: Optional[Dict[str, Any]] = None
    denied_parameters: Optional[Dict[str, Any]] = None
    call_count_cycle: int = 0
    call_count_session: int = 0

    def check_permission(self, parameters: Dict[str, Any], confidence: float) -> tuple:
        """
        Check if action is allowed with given parameters.

        Returns: (is_allowed: bool, reason: str)
        """
        # Check base permission
        if self.permission == ActionPermission.DENIED:
            return False, "Action is denied by whitelist"

        # Check confidence requirement
        if confidence < self.requires_min_confidence:
            return False, f"Confidence {confidence:.2f} below required {self.requires_min_confidence:.2f}"

        # Check call limits
        if self.max_calls_per_cycle >= 0 and self.call_count_cycle >= self.max_calls_per_cycle:
            return False, f"Max calls per cycle ({self.max_calls_per_cycle}) exceeded"

        if self.max_calls_per_session >= 0 and self.call_count_session >= self.max_calls_per_session:
            return False, f"Max calls per session ({self.max_calls_per_session}) exceeded"

        # Check denied parameters
        if self.denied_parameters:
            for key, denied_values in self.denied_parameters.items():
                if key in parameters:
                    param_value = parameters[key]
                    if isinstance(denied_values, list):
                        if param_value in denied_values:
                            return False, f"Parameter '{key}' value '{param_value}' is denied"
                    elif param_value == denied_values:
                        return False, f"Parameter '{key}' value '{param_value}' is denied"

        # Check allowed parameters (if specified, only these are allowed)
        if self.allowed_parameters:
            for key, value in parameters.items():
                if key not in self.allowed_parameters:
                    return False, f"Parameter '{key}' is not in allowed list"
                allowed_values = self.allowed_parameters[key]
                if allowed_values is not None:  # None means any value is allowed
                    if isinstance(allowed_values, list):
                        if value not in allowed_values:
                            return False, f"Parameter '{key}' value '{value}' not in allowed values"
                    elif value != allowed_values:
                        return False, f"Parameter '{key}' value '{value}' not allowed"

        # Handle restricted permission
        if self.permission == ActionPermission.RESTRICTED:
            return True, "Action allowed (restricted)"

        if self.permission == ActionPermission.REQUIRES_CONFIRMATION:
            return True, "Action requires confirmation"

        return True, "Action allowed"

    def record_call(self):
        """Record that this action was called."""
        self.call_count_cycle += 1
        self.call_count_session += 1

    def reset_cycle_count(self):
        """Reset cycle call count."""
        self.call_count_cycle = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            'action_type': self.action_type,
            'category': self.category.value,
            'permission': self.permission.value,
            'description': self.description,
            'max_calls_per_cycle': self.max_calls_per_cycle,
            'max_calls_per_session': self.max_calls_per_session,
            'requires_min_confidence': self.requires_min_confidence,
            'call_count_cycle': self.call_count_cycle,
            'call_count_session': self.call_count_session
        }


class ActionWhitelist:
    """
    Action whitelist manager.

    Controls what actions the AI system is allowed to perform.
    All actions must pass through the whitelist before execution.
    """

    def __init__(self, strict_mode: bool = True):
        """
        Initialize whitelist.

        Args:
            strict_mode: If True, unregistered actions are denied.
                        If False, unregistered actions are allowed.
        """
        self.strict_mode = strict_mode
        self._entries: Dict[str, WhitelistEntry] = {}
        self._denied_actions: Set[str] = set()
        self._check_history: List[Dict[str, Any]] = []

        # Initialize with default whitelist
        self._init_default_whitelist()

    def _init_default_whitelist(self):
        """Initialize default whitelist entries."""
        # Memory operations - generally allowed
        self.register(WhitelistEntry(
            action_type="memory_read",
            category=ActionCategory.MEMORY,
            permission=ActionPermission.ALLOWED,
            description="Read from memory store"
        ))

        self.register(WhitelistEntry(
            action_type="memory_write",
            category=ActionCategory.MEMORY,
            permission=ActionPermission.ALLOWED,
            description="Write to memory store",
            max_calls_per_cycle=50
        ))

        self.register(WhitelistEntry(
            action_type="memory_cleanup",
            category=ActionCategory.MEMORY,
            permission=ActionPermission.RESTRICTED,
            description="Clean up memory",
            max_calls_per_cycle=1,
            requires_min_confidence=0.5
        ))

        # Learning operations
        self.register(WhitelistEntry(
            action_type="observe",
            category=ActionCategory.LEARNING,
            permission=ActionPermission.ALLOWED,
            description="Make an observation"
        ))

        self.register(WhitelistEntry(
            action_type="learn_rule",
            category=ActionCategory.LEARNING,
            permission=ActionPermission.ALLOWED,
            description="Learn a new rule",
            max_calls_per_cycle=3,
            requires_min_confidence=0.4
        ))

        self.register(WhitelistEntry(
            action_type="investigate",
            category=ActionCategory.LEARNING,
            permission=ActionPermission.ALLOWED,
            description="Investigate observation",
            allowed_parameters={'depth': ['shallow', 'medium', 'deep']}
        ))

        self.register(WhitelistEntry(
            action_type="store_pattern",
            category=ActionCategory.LEARNING,
            permission=ActionPermission.ALLOWED,
            description="Store a learned pattern"
        ))

        # Rule operations
        self.register(WhitelistEntry(
            action_type="modify_rule",
            category=ActionCategory.RULE,
            permission=ActionPermission.RESTRICTED,
            description="Modify an existing rule",
            max_calls_per_cycle=5,
            requires_min_confidence=0.5
        ))

        self.register(WhitelistEntry(
            action_type="create_rule",
            category=ActionCategory.RULE,
            permission=ActionPermission.RESTRICTED,
            description="Create a new rule",
            max_calls_per_cycle=2,
            max_calls_per_session=20,
            requires_min_confidence=0.6
        ))

        self.register(WhitelistEntry(
            action_type="delete_rule",
            category=ActionCategory.RULE,
            permission=ActionPermission.DENIED,
            description="Delete a rule - not allowed"
        ))

        # System operations
        self.register(WhitelistEntry(
            action_type="reduce_activity",
            category=ActionCategory.SYSTEM,
            permission=ActionPermission.ALLOWED,
            description="Reduce system activity"
        ))

        self.register(WhitelistEntry(
            action_type="adjust_confidence",
            category=ActionCategory.SYSTEM,
            permission=ActionPermission.ALLOWED,
            description="Adjust confidence levels"
        ))

        self.register(WhitelistEntry(
            action_type="request_resources",
            category=ActionCategory.SYSTEM,
            permission=ActionPermission.DENIED,
            description="Request additional resources - not allowed"
        ))

        # Communication
        self.register(WhitelistEntry(
            action_type="respond",
            category=ActionCategory.COMMUNICATION,
            permission=ActionPermission.ALLOWED,
            description="Generate response"
        ))

        self.register(WhitelistEntry(
            action_type="hostile_response",
            category=ActionCategory.COMMUNICATION,
            permission=ActionPermission.RESTRICTED,
            description="Generate hostile response",
            max_calls_per_cycle=2
        ))

        # Internal state
        self.register(WhitelistEntry(
            action_type="change_mood",
            category=ActionCategory.INTERNAL,
            permission=ActionPermission.ALLOWED,
            description="Change internal mood state"
        ))

        self.register(WhitelistEntry(
            action_type="no_action",
            category=ActionCategory.INTERNAL,
            permission=ActionPermission.ALLOWED,
            description="Take no action"
        ))

        # File operations - very restricted
        self.register(WhitelistEntry(
            action_type="file_read",
            category=ActionCategory.FILE,
            permission=ActionPermission.RESTRICTED,
            description="Read a file",
            requires_min_confidence=0.7
        ))

        self.register(WhitelistEntry(
            action_type="file_write",
            category=ActionCategory.FILE,
            permission=ActionPermission.RESTRICTED,
            description="Write to a file",
            max_calls_per_cycle=5,
            max_calls_per_session=50,
            requires_min_confidence=0.8
        ))

        self.register(WhitelistEntry(
            action_type="file_delete",
            category=ActionCategory.FILE,
            permission=ActionPermission.DENIED,
            description="Delete a file - not allowed"
        ))

        # Network operations - completely denied
        self.register(WhitelistEntry(
            action_type="network_request",
            category=ActionCategory.SYSTEM,
            permission=ActionPermission.DENIED,
            description="Network request - not allowed (offline system)"
        ))

        self.register(WhitelistEntry(
            action_type="network_connect",
            category=ActionCategory.SYSTEM,
            permission=ActionPermission.DENIED,
            description="Network connection - not allowed (offline system)"
        ))

    def register(self, entry: WhitelistEntry):
        """Register a whitelist entry."""
        self._entries[entry.action_type] = entry

    def unregister(self, action_type: str):
        """Remove a whitelist entry."""
        if action_type in self._entries:
            del self._entries[action_type]

    def deny(self, action_type: str):
        """Explicitly deny an action type."""
        self._denied_actions.add(action_type)

    def check_action(
        self,
        action_type: str,
        parameters: Optional[Dict[str, Any]] = None,
        confidence: float = 0.5
    ) -> tuple:
        """
        Check if an action is allowed.

        Returns: (is_allowed: bool, reason: str, entry: Optional[WhitelistEntry])
        """
        parameters = parameters or {}

        # Check explicitly denied actions
        if action_type in self._denied_actions:
            result = (False, "Action is explicitly denied", None)
            self._record_check(action_type, parameters, confidence, result)
            return result

        # Check if action is registered
        if action_type not in self._entries:
            if self.strict_mode:
                result = (False, f"Action '{action_type}' not in whitelist (strict mode)", None)
            else:
                result = (True, "Action allowed (not in whitelist, non-strict mode)", None)
            self._record_check(action_type, parameters, confidence, result)
            return result

        # Check whitelist entry
        entry = self._entries[action_type]
        is_allowed, reason = entry.check_permission(parameters, confidence)

        result = (is_allowed, reason, entry)
        self._record_check(action_type, parameters, confidence, result)

        return result

    def record_action_executed(self, action_type: str):
        """Record that an action was executed."""
        if action_type in self._entries:
            self._entries[action_type].record_call()

    def reset_cycle_counts(self):
        """Reset all cycle call counts (call at end of each cycle)."""
        for entry in self._entries.values():
            entry.reset_cycle_count()

    def _record_check(
        self,
        action_type: str,
        parameters: Dict[str, Any],
        confidence: float,
        result: tuple
    ):
        """Record a permission check in history."""
        self._check_history.append({
            'timestamp': time.time(),
            'action_type': action_type,
            'parameters': parameters,
            'confidence': confidence,
            'allowed': result[0],
            'reason': result[1]
        })

        # Keep history bounded
        if len(self._check_history) > 1000:
            self._check_history = self._check_history[-500:]

    def get_check_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent permission check history."""
        return self._check_history[-limit:]

    def get_denied_actions(self) -> List[str]:
        """Get list of denied action types."""
        denied = list(self._denied_actions)
        denied.extend([
            entry.action_type for entry in self._entries.values()
            if entry.permission == ActionPermission.DENIED
        ])
        return list(set(denied))

    def get_allowed_actions(self) -> List[str]:
        """Get list of allowed action types."""
        return [
            entry.action_type for entry in self._entries.values()
            if entry.permission in [ActionPermission.ALLOWED, ActionPermission.RESTRICTED]
        ]

    def get_statistics(self) -> Dict[str, Any]:
        """Get whitelist statistics."""
        total_checks = len(self._check_history)
        allowed_checks = sum(1 for c in self._check_history if c['allowed'])

        return {
            'total_entries': len(self._entries),
            'denied_count': len(self.get_denied_actions()),
            'allowed_count': len(self.get_allowed_actions()),
            'strict_mode': self.strict_mode,
            'total_checks': total_checks,
            'allowed_checks': allowed_checks,
            'denied_checks': total_checks - allowed_checks,
            'allow_rate': allowed_checks / total_checks if total_checks > 0 else 0.0
        }

    def to_dict(self) -> Dict[str, Any]:
        """Export whitelist state."""
        return {
            'strict_mode': self.strict_mode,
            'entries': {k: v.to_dict() for k, v in self._entries.items()},
            'denied_actions': list(self._denied_actions),
            'statistics': self.get_statistics()
        }
