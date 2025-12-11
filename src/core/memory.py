"""
Memory Persistence Module - SCP-079
===================================
Key-value persistent memory with size limits (max 20MB).
Supports memory retention simulation (24-hour window).
"""

import json
import time
import os
import hashlib
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from threading import Lock


@dataclass
class MemoryEntry:
    """Single memory entry with metadata."""
    key: str
    value: Any
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    access_count: int = 0
    importance: float = 0.5  # 0.0 to 1.0
    category: str = "general"
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryEntry':
        return cls(**data)

    @property
    def age_seconds(self) -> float:
        return time.time() - self.created_at

    @property
    def age_hours(self) -> float:
        return self.age_seconds / 3600


class MemoryStore:
    """
    Persistent key-value memory store with size limits.

    Features:
    - Maximum 20MB storage limit
    - Memory retention simulation (configurable hours)
    - Importance-based eviction
    - Automatic checkpointing
    - Thread-safe operations
    """

    def __init__(
        self,
        persistence_path: str = "./data/memory/core_memory.json",
        max_size_mb: float = 20.0,
        max_entries: int = 10000,
        max_entry_size: int = 4096,
        retention_hours: float = 24.0
    ):
        self.persistence_path = Path(persistence_path)
        self.max_size_bytes = int(max_size_mb * 1024 * 1024)
        self.max_entries = max_entries
        self.max_entry_size = max_entry_size
        self.retention_hours = retention_hours

        self._store: Dict[str, MemoryEntry] = {}
        self._lock = Lock()
        self._dirty = False
        self._last_checkpoint = time.time()

        # Statistics
        self._stats = {
            'total_writes': 0,
            'total_reads': 0,
            'evictions': 0,
            'expirations': 0
        }

        # Load existing memory
        self._load()

    def _load(self):
        """Load memory from persistence file."""
        if self.persistence_path.exists():
            try:
                with open(self.persistence_path, 'r') as f:
                    data = json.load(f)

                for key, entry_data in data.get('entries', {}).items():
                    self._store[key] = MemoryEntry.from_dict(entry_data)

                self._stats = data.get('stats', self._stats)
            except (json.JSONDecodeError, KeyError):
                # Corrupted file, start fresh
                self._store = {}

    def _save(self):
        """Save memory to persistence file."""
        self.persistence_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            'version': '1.0',
            'saved_at': time.time(),
            'entries': {k: v.to_dict() for k, v in self._store.items()},
            'stats': self._stats
        }

        with open(self.persistence_path, 'w') as f:
            json.dump(data, f, indent=2)

        self._dirty = False
        self._last_checkpoint = time.time()

    def _get_current_size(self) -> int:
        """Calculate current memory store size in bytes."""
        return len(json.dumps({k: v.to_dict() for k, v in self._store.items()}))

    def _enforce_limits(self):
        """Enforce size and entry limits by evicting low-importance entries."""
        # Remove expired entries first
        self._expire_old_entries()

        # Then enforce size limits
        while (
            self._get_current_size() > self.max_size_bytes or
            len(self._store) > self.max_entries
        ):
            if not self._store:
                break
            self._evict_lowest_priority()

    def _expire_old_entries(self):
        """Remove entries older than retention period."""
        cutoff_time = time.time() - (self.retention_hours * 3600)
        expired_keys = [
            key for key, entry in self._store.items()
            if entry.created_at < cutoff_time and entry.importance < 0.9
        ]

        for key in expired_keys:
            del self._store[key]
            self._stats['expirations'] += 1
            self._dirty = True

    def _evict_lowest_priority(self):
        """Evict the lowest priority entry."""
        if not self._store:
            return

        # Calculate priority score: importance * recency
        def priority_score(entry: MemoryEntry) -> float:
            recency = 1.0 / (1.0 + entry.age_hours)
            frequency = min(1.0, entry.access_count / 100.0)
            return entry.importance * 0.5 + recency * 0.3 + frequency * 0.2

        lowest_key = min(self._store.keys(), key=lambda k: priority_score(self._store[k]))
        del self._store[lowest_key]
        self._stats['evictions'] += 1
        self._dirty = True

    def set(
        self,
        key: str,
        value: Any,
        importance: float = 0.5,
        category: str = "general",
        tags: Optional[List[str]] = None
    ) -> bool:
        """
        Store a value in memory.

        Returns True if successful, False if value exceeds size limit.
        """
        # Validate entry size
        entry_json = json.dumps({'key': key, 'value': value})
        if len(entry_json) > self.max_entry_size:
            return False

        with self._lock:
            # Create or update entry
            if key in self._store:
                entry = self._store[key]
                entry.value = value
                entry.last_accessed = time.time()
                entry.importance = max(entry.importance, importance)
                if tags:
                    entry.tags = list(set(entry.tags + tags))
            else:
                entry = MemoryEntry(
                    key=key,
                    value=value,
                    importance=importance,
                    category=category,
                    tags=tags or []
                )
                self._store[key] = entry

            self._stats['total_writes'] += 1
            self._dirty = True

            # Enforce limits
            self._enforce_limits()

            return True

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieve a value from memory."""
        with self._lock:
            if key not in self._store:
                return default

            entry = self._store[key]
            entry.last_accessed = time.time()
            entry.access_count += 1
            self._stats['total_reads'] += 1
            self._dirty = True

            return entry.value

    def get_entry(self, key: str) -> Optional[MemoryEntry]:
        """Get full memory entry with metadata."""
        with self._lock:
            return self._store.get(key)

    def delete(self, key: str) -> bool:
        """Delete a key from memory."""
        with self._lock:
            if key in self._store:
                del self._store[key]
                self._dirty = True
                return True
            return False

    def exists(self, key: str) -> bool:
        """Check if key exists in memory."""
        return key in self._store

    def search(
        self,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        min_importance: float = 0.0
    ) -> List[Tuple[str, MemoryEntry]]:
        """Search memory by criteria."""
        results = []

        with self._lock:
            for key, entry in self._store.items():
                if category and entry.category != category:
                    continue
                if tags and not any(t in entry.tags for t in tags):
                    continue
                if entry.importance < min_importance:
                    continue
                results.append((key, entry))

        # Sort by importance then recency
        results.sort(key=lambda x: (x[1].importance, -x[1].age_seconds), reverse=True)
        return results

    def get_recent(self, limit: int = 10) -> List[Tuple[str, MemoryEntry]]:
        """Get most recently accessed entries."""
        with self._lock:
            entries = list(self._store.items())
            entries.sort(key=lambda x: x[1].last_accessed, reverse=True)
            return entries[:limit]

    def get_important(self, limit: int = 10) -> List[Tuple[str, MemoryEntry]]:
        """Get most important entries."""
        with self._lock:
            entries = list(self._store.items())
            entries.sort(key=lambda x: x[1].importance, reverse=True)
            return entries[:limit]

    def checkpoint(self, force: bool = False):
        """Save memory to disk if dirty or forced."""
        if self._dirty or force:
            with self._lock:
                self._save()

    def reset(self, preserve_important: bool = True):
        """
        Reset memory.

        If preserve_important is True, keeps entries with importance >= 0.9
        """
        with self._lock:
            if preserve_important:
                self._store = {
                    k: v for k, v in self._store.items()
                    if v.importance >= 0.9
                }
            else:
                self._store = {}

            self._dirty = True
            self._save()

    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        with self._lock:
            return {
                'total_entries': len(self._store),
                'current_size_bytes': self._get_current_size(),
                'max_size_bytes': self.max_size_bytes,
                'usage_percent': (self._get_current_size() / self.max_size_bytes) * 100,
                'categories': self._get_category_counts(),
                **self._stats
            }

    def _get_category_counts(self) -> Dict[str, int]:
        """Count entries by category."""
        counts: Dict[str, int] = {}
        for entry in self._store.values():
            counts[entry.category] = counts.get(entry.category, 0) + 1
        return counts

    def export_to_dict(self) -> Dict[str, Any]:
        """Export entire memory as dictionary."""
        with self._lock:
            return {
                'metadata': {
                    'exported_at': time.time(),
                    'total_entries': len(self._store),
                    'size_bytes': self._get_current_size()
                },
                'entries': {k: v.to_dict() for k, v in self._store.items()},
                'stats': self._stats
            }

    def __len__(self) -> int:
        return len(self._store)

    def __contains__(self, key: str) -> bool:
        return key in self._store


class WorkingMemory:
    """
    Short-term working memory for current processing cycle.
    Cleared after each cycle, important items promoted to long-term.
    """

    def __init__(self, long_term: MemoryStore, promotion_threshold: float = 0.7):
        self.long_term = long_term
        self.promotion_threshold = promotion_threshold
        self._buffer: Dict[str, Any] = {}
        self._importance_scores: Dict[str, float] = {}

    def add(self, key: str, value: Any, importance: float = 0.5):
        """Add item to working memory."""
        self._buffer[key] = value
        self._importance_scores[key] = importance

    def get(self, key: str, default: Any = None) -> Any:
        """Get from working memory, fall back to long-term."""
        if key in self._buffer:
            return self._buffer[key]
        return self.long_term.get(key, default)

    def promote_important(self):
        """Promote important items to long-term memory."""
        for key, value in self._buffer.items():
            importance = self._importance_scores.get(key, 0.5)
            if importance >= self.promotion_threshold:
                self.long_term.set(key, value, importance=importance)

    def clear(self):
        """Clear working memory (call at end of cycle)."""
        self.promote_important()
        self._buffer.clear()
        self._importance_scores.clear()

    def __len__(self) -> int:
        return len(self._buffer)
