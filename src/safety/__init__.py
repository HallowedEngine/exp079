"""
Safety Module - SCP-079
=======================
Contains safety mechanisms:
- Sandbox limits (CPU, RAM, file access)
- Action whitelist
- Kill switch (software and hardware interface)
"""

from .sandbox import SandboxLimits, ResourceMonitor
from .whitelist import ActionWhitelist, WhitelistEntry
from .killswitch import KillSwitch, KillSwitchStatus

__all__ = [
    'SandboxLimits',
    'ResourceMonitor',
    'ActionWhitelist',
    'WhitelistEntry',
    'KillSwitch',
    'KillSwitchStatus'
]
