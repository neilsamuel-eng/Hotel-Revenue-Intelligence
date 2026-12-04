"""Simulate new booking decisions without changing existing reservation rates."""

from dataclasses import dataclass
from itertools import product
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class Booking:
    rate: float
    cancel_probability: float


@dataclass(frozen=True)
class Policy:
    capacity: int
    commission: float
    relocation_cost: float
    elasticity: float
    reference_rate: float
    min_rate: float
    max_rate: float
    max_extra_inventory: int
    max_displacement_probability: float

    def __post_init__(self) -> None:
        values = (
            self.commission,
            self.relocation_cost,
            self.elasticity,
            self.reference_rate,
            self.min_rate,
            self.max_rate,
            self.max_displacement_probability,
        )
        if (
            not np.isfinite(values).all()
            or self.capacity < 1
            or not 0 <= self.commission < 1
            or self.relocation_cost < 0
            or self.elasticity < 0
            or self.max_extra_inventory < 0
            or not 0 < self.min_rate <= self.reference_rate <= self.max_rate
            or not 0 <= self.max_displacement_probability <= 1
        ):
            raise ValueError("Invalid simulation policy")


@dataclass(frozen=True)
class Strategy:
    price: float
    booking_limit: int


@dataclass(frozen=True)
class Outcome:
    strategy: Strategy
    expected_net_revenue: float
    revenue_p05: float
    revenue_p95: float
    displacement_probability: float
    expected_occupancy: float


def compare(
    existing: Iterable[Booking],
    demand: float,
    cancellation: float,
    policy: Policy,
    strategies: Iterable[Strategy],
    *,
    seed: int,
    samples: int = 3000,
) -> list[Outcome]:
    bookings = tuple(existing)
    if (
        not np.isfinite(demand)
        or not 0 <= demand <= 1_000_000
        or not 0 <= cancellation <= 1
        or not 10 <= samples <= 100_000
        or len(bookings) > policy.capacity + policy.max_extra_inventory
        or any(
            not np.isfinite(item.rate)
            or item.rate < 0
            or not 0 <= item.cancel_probability <= 1
            for item in bookings
        )
    ):
        raise ValueError("Invalid demand or reservation inputs")
    rng = np.random.default_rng(seed)
    fixed_arrivals = rng.random((samples, len(bookings))) >= [
        item.cancel_probability for item in bookings
    ]
    cumulative = fixed_arrivals.cumsum(axis=1)
    fixed_revenue = (
        (cumulative <= policy.capacity)
        * fixed_arrivals
        * [item.rate for item in bookings]
    ).sum(axis=1)
    fixed_count = fixed_arrivals.sum(axis=1)
    max_new = policy.capacity + policy.max_extra_inventory - len(bookings)
    if samples * max_new > 10_000_000:
        raise ValueError("Simulation exceeds its memory budget")
    upper_demand = (
        demand * (policy.min_rate / policy.reference_rate) ** -policy.elasticity
    )
    demand_candidates = rng.poisson(upper_demand, samples)
    demand_seed = seed + 1
    cancellation_draws = rng.random((samples, max_new))
    outcomes = []
    for strategy in strategies:
        if (
            type(strategy.booking_limit) is not int
            or not policy.min_rate <= strategy.price <= policy.max_rate
            or not len(bookings)
            <= strategy.booking_limit
            <= policy.capacity + policy.max_extra_inventory
        ):
            raise ValueError("Infeasible price or inventory strategy")
        arrival_demand = (
            demand * (strategy.price / policy.reference_rate) ** -policy.elasticity
        )
        realized = (
            np.random.default_rng(demand_seed).binomial(
                demand_candidates, arrival_demand / upper_demand
            )
            if upper_demand
            else np.zeros(samples, dtype=int)
        )
        accepted = np.minimum(realized, strategy.booking_limit - len(bookings))
        new_arrivals = (
            (np.arange(max_new) < accepted[:, None])
            & (cancellation_draws >= cancellation)
        ).sum(axis=1)
        occupied = np.minimum(policy.capacity, fixed_count + new_arrivals)
        displaced = fixed_count + new_arrivals - occupied
        new_revenue = (
            occupied - np.minimum(fixed_count, policy.capacity)
        ) * strategy.price
        net = (fixed_revenue + new_revenue) * (
            1 - policy.commission
        ) - displaced * policy.relocation_cost
        p05, p95 = np.quantile(net, [0.05, 0.95])
        outcomes.append(
            Outcome(
                strategy,
                float(net.mean()),
                float(p05),
                float(p95),
                float((displaced > 0).mean()),
                float(occupied.mean() / policy.capacity),
            )
        )
    return outcomes


def optimize(
    existing: Iterable[Booking],
    demand: float,
    cancellation: float,
    policy: Policy,
    prices: Iterable[float],
    limits: Iterable[int],
    *,
    seed: int,
) -> Outcome:
    outcomes = compare(
        existing,
        demand,
        cancellation,
        policy,
        (Strategy(p, n) for p, n in product(prices, limits)),
        seed=seed,
    )
    acceptable = [
        outcome
        for outcome in outcomes
        if outcome.displacement_probability <= policy.max_displacement_probability
    ]
    if not acceptable:
        raise ValueError("No feasible strategy meets the displacement limit")
    return max(
        acceptable,
        key=lambda outcome: (
            outcome.expected_net_revenue,
            -outcome.displacement_probability,
        ),
    )
