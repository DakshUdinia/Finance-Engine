from __future__ import annotations


def dcf(
    fcf_inr: float,
    growth_pct_5y: float,
    terminal_growth_pct: float,
    discount_pct: float,
    shares_outstanding: float,
) -> float:
    """Two-stage discounted cash flow (simplified).

    Stage 1: explicit 5-year forecast at growth_pct_5y.
    Stage 2: Gordon-growth terminal value at terminal_growth_pct.
    Returns fair value per share in INR.
    """
    g = growth_pct_5y / 100.0
    t = terminal_growth_pct / 100.0
    r = discount_pct / 100.0

    if r <= t:
        raise ValueError("discount rate must exceed terminal growth rate")

    pv = 0.0
    fcf = fcf_inr
    for year in range(1, 6):
        fcf = fcf * (1 + g)
        pv += fcf / ((1 + r) ** year)

    fcf_terminal = fcf * (1 + t)
    terminal_value = fcf_terminal / (r - t)
    pv_terminal = terminal_value / ((1 + r) ** 5)

    equity_value = pv + pv_terminal
    return equity_value / shares_outstanding


def pe_vs_sector(pe: float, sector_pe: float) -> float:
    """Margin of safety vs sector PE. Positive => cheaper than sector."""
    if sector_pe <= 0:
        raise ValueError("sector_pe must be positive")
    return (sector_pe - pe) / sector_pe * 100.0
