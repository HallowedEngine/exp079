"""
Core Module - SCP-079 Autonomous Learning Core
==============================================
Contains the fundamental components:
- State management
- Memory persistence
- Learning loop
- Rule engine
- Main kernel
"""

from .state import SystemState, StateManager
from .memory import MemoryStore
from .rules import RuleEngine
from .learning_loop import LearningLoop
from .kernel import Kernel

__all__ = [
    'SystemState',
    'StateManager',
    'MemoryStore',
    'RuleEngine',
    'LearningLoop',
    'Kernel'
]
