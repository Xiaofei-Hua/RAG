"""Bounded Personalized PageRank and short-path utilities."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import isfinite

__all__ = ["PPRResult", "bounded_shortest_paths", "personalized_pagerank"]


@dataclass(frozen=True)
class PPRResult:
    scores: dict[str, float]
    converged: bool
    iterations: int
    degraded: bool


def _bounded_reachable(
    adjacency: dict[str, dict[str, float]],
    seeds: set[str],
    maximum: int,
) -> list[str]:
    queue = deque(sorted(seed for seed in seeds if seed in adjacency))
    visited: set[str] = set()
    while queue and len(visited) < maximum:
        node = queue.popleft()
        if node in visited:
            continue
        visited.add(node)
        for neighbor in sorted(adjacency.get(node, {})):
            if neighbor not in visited and neighbor in adjacency:
                queue.append(neighbor)
    return sorted(visited)


def personalized_pagerank(
    adjacency: dict[str, dict[str, float]],
    seeds: set[str],
    *,
    alpha: float = 0.85,
    max_iterations: int = 30,
    tolerance: float = 1e-6,
    max_nodes: int = 5000,
) -> PPRResult:
    """Run deterministic, bounded PPR over the seed-reachable subgraph."""
    bounded_seeds = {seed for seed in seeds if seed in adjacency}
    nodes = _bounded_reachable(adjacency, bounded_seeds, max(1, int(max_nodes)))
    if not nodes or not bounded_seeds:
        return PPRResult({}, converged=True, iterations=0, degraded=False)
    alpha = max(0.0, min(float(alpha), 0.99))
    personalization = {
        node: (1.0 / len(bounded_seeds) if node in bounded_seeds else 0.0) for node in nodes
    }
    transitions = {}
    for node in nodes:
        edges = {
            neighbor: float(weight)
            for neighbor, weight in adjacency[node].items()
            if neighbor in personalization and isfinite(float(weight)) and float(weight) > 0
        }
        transitions[node] = (edges, sum(edges.values()))

    scores = dict(personalization)
    for iteration in range(1, max(1, int(max_iterations)) + 1):
        updated = {node: (1.0 - alpha) * share for node, share in personalization.items()}
        dangling_mass = 0.0
        for node, (edges, total) in transitions.items():
            if not total:
                dangling_mass += scores[node]
            for neighbor, weight in edges.items():
                updated[neighbor] += alpha * scores[node] * weight / total
        if dangling_mass:
            for node in nodes:
                updated[node] += alpha * dangling_mass * personalization[node]
        total_score = sum(updated.values())
        if total_score > 0:
            updated = {node: max(0.0, score / total_score) for node, score in updated.items()}
        delta = sum(abs(updated[node] - scores[node]) for node in nodes)
        scores = updated
        if delta <= max(0.0, float(tolerance)):
            return PPRResult(scores, converged=True, iterations=iteration, degraded=False)
    return PPRResult(scores, converged=False, iterations=iteration, degraded=True)


def bounded_shortest_paths(
    adjacency: dict[str, dict[str, float]],
    seeds: set[str],
    *,
    max_depth: int = 3,
    max_paths: int = 8,
) -> list[list[str]]:
    """Return deterministic short paths connecting seed pairs."""
    ordered = sorted(seeds.intersection(adjacency))
    paths = []
    for index, start in enumerate(ordered[:-1]):
        targets = ordered[index + 1 :]
        pending = set(targets)
        routes = {start: [start]}
        queue = deque([start])
        while queue and pending:
            node = queue.popleft()
            if len(routes[node]) > max(0, int(max_depth)):
                break
            for neighbor in sorted(adjacency[node]):
                if neighbor not in routes and neighbor in adjacency:
                    routes[neighbor] = [*routes[node], neighbor]
                    pending.discard(neighbor)
                    queue.append(neighbor)
        for target in targets:
            if target in routes:
                paths.append(routes[target])
                if len(paths) >= max(1, int(max_paths)):
                    return paths
    return paths
