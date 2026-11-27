"""
Session-isolated state management for RetailPlan AI.
Ensures one user's uploaded data is never visible to another user.
"""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, Optional
import pandas as pd

from app.models import (
    BrandingConfig,
    DrawingPowerConfig,
    EventConfig,
    ForecastConfig,
    InventoryPolicyConfig,
    OptimizationConfig,
)

SESSION_TTL_SECONDS = 4 * 3600  # 4 hours


@dataclass
class PlanningSession:
    session_id: str
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    is_demo: bool = False
    data_source_label: str = "No dataset loaded"
    branding: BrandingConfig = field(default_factory=BrandingConfig)

    # Raw & validated tables
    tables: Dict[str, pd.DataFrame] = field(default_factory=dict)
    validation_report: Dict[str, Any] = field(default_factory=dict)
    excluded_sales_indices: set = field(default_factory=set)

    # Active planning parameters
    forecast_config: ForecastConfig = field(default_factory=ForecastConfig)
    event_config: EventConfig = field(default_factory=EventConfig)
    inventory_policy: InventoryPolicyConfig = field(default_factory=InventoryPolicyConfig)
    optimization_config: OptimizationConfig = field(default_factory=OptimizationConfig)
    drawing_power_config: DrawingPowerConfig = field(default_factory=DrawingPowerConfig)

    # Overrides & computed results
    forecast_overrides: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    forecast_result: Optional[Dict[str, Any]] = None
    event_result: Optional[Dict[str, Any]] = None
    inventory_result: Optional[Dict[str, Any]] = None
    optimization_result: Optional[Dict[str, Any]] = None
    financial_result: Optional[Dict[str, Any]] = None
    recommendations: list = field(default_factory=list)

    # Saved scenarios for comparison
    scenarios: Dict[str, Dict[str, Any]] = field(default_factory=dict)


class SessionStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: Dict[str, PlanningSession] = {}
        self._demo_cache: Optional[Dict[str, pd.DataFrame]] = None

    def get_demo_tables(self) -> Dict[str, pd.DataFrame]:
        if self._demo_cache is None:
            from app.data_generator import generate_demo_dataset
            self._demo_cache = generate_demo_dataset()
        return {k: v.copy() for k, v in self._demo_cache.items()}

    def get_or_create(self, session_id: Optional[str] = None) -> PlanningSession:
        with self._lock:
            self._cleanup_expired()
            if session_id and session_id in self._sessions:
                sess = self._sessions[session_id]
                sess.last_accessed = time.time()
                return sess
            new_id = session_id or str(uuid.uuid4())
            sess = PlanningSession(session_id=new_id)
            self._sessions[new_id] = sess
            return sess

    def get(self, session_id: str) -> Optional[PlanningSession]:
        with self._lock:
            sess = self._sessions.get(session_id)
            if sess:
                sess.last_accessed = time.time()
            return sess

    def delete(self, session_id: str) -> bool:
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                return True
            return False

    def _cleanup_expired(self) -> None:
        now = time.time()
        expired = [sid for sid, s in self._sessions.items() if now - s.last_accessed > SESSION_TTL_SECONDS]
        for sid in expired:
            del self._sessions[sid]


store = SessionStore()
