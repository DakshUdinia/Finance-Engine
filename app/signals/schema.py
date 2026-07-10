from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class Signal(BaseModel):
    ticker: str
    action: str  # BUY | SELL | ACCUMULATE | REDUCE | NO_SIGNAL
    conviction: int = Field(ge=1, le=10)
    p_win: float = Field(gt=0.0, lt=1.0)
    entry_price: float
    stop_price: float
    target_price: float
    horizon_days: int = Field(ge=1)
    position_size_inr: float = 0.0
    reasoning: str = ""
    sources: list[str] = Field(default_factory=list)

    @field_validator("action")
    @classmethod
    def _valid_action(cls, v: str) -> str:
        allowed = {"BUY", "SELL", "ACCUMULATE", "REDUCE", "NO_SIGNAL"}
        v = v.upper()
        if v not in allowed:
            raise ValueError(f"action must be one of {allowed}")
        return v

    @model_validator(mode="after")
    def _validate_sides(self) -> "Signal":
        if self.action in ("BUY", "ACCUMULATE"):
            if not (self.stop_price < self.entry_price < self.target_price):
                raise ValueError("For BUY side, stop < entry < target required")
        elif self.action in ("SELL", "REDUCE"):
            if not (self.target_price < self.entry_price < self.stop_price):
                raise ValueError("For SELL side, target < entry < stop required")
        return self
