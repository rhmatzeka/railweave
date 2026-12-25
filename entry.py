"""Design a compact railway from a weighted point cloud and its peaks."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from scipy.sparse.csgraph import minimum_spanning_tree, floyd_warshall


def design(city):
    xy = np.asarray(city["peaks"], float)
    people = np.asarray(city["people"], float)
    n = len(xy)
    direct = cdist(xy, xy)
    tree = minimum_spanning_tree(direct).toarray()
    graph = tree + tree.T
    weights = people[:, 2] / people[:, 2].sum()
    # Dense cells are more likely to sustain service. Keep a reserve for
    # lower-density districts but avoid blanketing the entire fringe.
    dense = weights[people[:, 2] >= 2000].sum()
    reach = np.clip(0.78 * dense + 0.17, 0.53, 0.75)
    # Sparse service in smaller metros makes redundant outer routes costly.
    small = np.clip((4.1e6 - people[:, 2].sum()) / 1.5e6, 0, 1)
    risk = min(.38, .045 + .34 * small)
    target = 1.41 + .23 * risk

    # Each tree edge defines a cut. A shortcut protects all cuts it crosses.
    tree_a, tree_b = np.nonzero(tree)
    dist = floyd_warshall(graph, directed=False)
    side = dist[:, tree_a] < dist[:, tree_b]
    lengths = tree[tree_a, tree_b]
    i, j = np.triu_indices(n, 1)
    span = direct[i, j]
    cuts = side[i] != side[j]
    inv = 1 / (direct + np.eye(n))
    while True:
        fragile = lengths.sum() / (graph.sum() / 2)
        detour = (dist[i, j] / span).mean()
        if fragile < risk and detour < target:
            break
        # Adding an undirected edge shortens a pair in at most one direction.
        useful = np.flatnonzero((dist[i, j] > span + 1e-8) &
                                ((dist[i, j] / span > 1.15) | (cuts @ lengths > 0)))
        if not useful.size:
            break
        a, b = i[useful], j[useful]
        via = dist[a, :, None] + dist[b, None, :] + span[useful, None, None]
        savings = (np.maximum(dist - via, 0) * inv).sum(axis=(1, 2))
        utility = savings / span[useful]
        if fragile >= risk:
            utility += (cuts[useful] @ lengths) / span[useful] * (5 if detour >= target else 100)
        pick = useful[utility.argmax()]
        u, v = i[pick], j[pick]
        graph[u, v] = graph[v, u] = span[pick]
        lengths[cuts[pick]] = 0
        dist = floyd_warshall(graph, directed=False)

    links = list(zip(*np.nonzero(np.triu(graph))))
    nodes = xy.tolist()
    # Cover the population within one km of each segment.
    points = people[:, :2]
    def cover(a, b):
        d = b - a
        t = np.clip(((points - a) @ d) / (d @ d), 0, 1)
        off = points - a - t[:, None] * d
        return np.einsum('ij,ij->i', off, off) < 0.999

    # Bend a straight corridor slightly if it nets extra residents after
    # accounting for those who would lose access on the opposite side.
    counts = sum(cover(xy[u], xy[v]).astype(int) for u, v in links)
    price = np.quantile(weights, .93)
    for e, (u, v) in enumerate(links.copy()):
        a, b = xy[u], xy[v]
        length = np.linalg.norm(b - a)
        normal = np.array([a[1] - b[1], b[0] - a[0]]) / length
        counts -= cover(a, b)
        available = weights * (counts == 0)
        best = available @ cover(a, b)
        bend = None
        # The triangle adds at most 2% to the distance of this link.
        for t in (.25, .5, .75):
            for offset in (-.09, -.055, -.025, .025, .055, .09):
                mid = a + t * (b - a) + offset * length * normal
                if np.max(np.abs(mid)) > 30:
                    continue
                extra = np.linalg.norm(mid - a) + np.linalg.norm(mid - b) - length
                if extra > .02 * length:
                    continue
                benefit = available @ (cover(a, mid) | cover(mid, b)) - price * extra * 3
                if benefit > best:
                    best, bend = benefit, mid
        if bend is None:
            counts += cover(a, b)
        else:
            counts += cover(a, bend).astype(int) + cover(bend, b)
            links[e] = (u, len(nodes))
            links.append((len(nodes), v))
            nodes.append(bend.tolist())
    served = counts > 0

    # Evaluate a small set of potential stops in the densest remaining cells.
    # Precompute neighbourhoods once so growth scales with the number of stops.
    index = cKDTree(points)
    nearby = index.query_ball_point(points, 0.999, return_sorted=True)
    while weights[served].sum() < reach:
        ids = np.flatnonzero((~served) & (weights > 0))
        ids = ids[np.argsort(-weights[ids], kind="stable")[:150]]
        left = weights * ~served
        centers = []
        for i in ids:
            adj = nearby[i]
            centers.append(left[adj] @ points[adj] / left[adj].sum())
        stops = np.vstack([points[ids], centers])
        # A new junction can lie anywhere on a segment. Project all candidate
        # stops onto each existing link, and keep the least expensive branch.
        a, b = np.asarray(nodes)[np.asarray(links)].transpose(1, 0, 2)
        delta = b - a
        offset = stops[:, None] - a
        pos = np.clip(np.einsum("ijk,jk->ij", offset, delta) /
                      np.einsum("ij,ij->i", delta, delta), 0, 1)
        gap = offset - delta * pos[:, :, None]
        dist2 = np.einsum("ijk,ijk->ij", gap, gap)
        edge = dist2.argmin(axis=1)
        frac = pos[np.arange(len(stops)), edge]
        junctions = a[edge] + delta[edge] * frac[:, None]
        cost = np.sqrt(dist2.min(axis=1))
        gain = np.array([left[k].sum() for k in index.query_ball_point(stops, .999, return_sorted=True)])
        shortlist = np.argsort(-gain / (cost + .5), kind="stable")[:16]
        best = 0
        for k in shortlist:
            if cost[k] < .01:
                continue
            start, end = junctions[k], stops[k]
            # Remove any excess beyond the last useful catchment boundary.
            vec = (end - start) / cost[k]
            rel = points - start
            along = rel @ vec
            normal2 = np.einsum("ij,ij->i", rel, rel) - along**2
            eligible = (~served) & (normal2 < .998) & (along > 0)
            first = along[eligible] - np.sqrt(.998 - normal2[eligible])
            order = np.argsort(first)
            horizon = first[order].clip(min=.05)
            value = np.cumsum(weights[eligible][order]) / (horizon + .38)
            value[horizon > cost[k] + .1] = 0
            if value.size and value.max() > best:
                best = value.max()
                choice = k, start + vec * horizon[value.argmax()]
        if not best:
            break
        k, end = choice
        hit = cover(junctions[k], end)
        if not (hit & ~served).any():
            break
        served |= hit
        u, v = links[edge[k]]
        if 1e-7 < frac[k] < 1 - 1e-7:
            src = len(nodes)
            nodes.append(junctions[k].tolist())
            links[edge[k]] = (u, src)
            links.append((src, v))
        else:
            src = u if frac[k] <= .5 else v
        links.append((src, len(nodes)))
        nodes.append(end.tolist())
    return dict(nodes=nodes, links=np.asarray(links).tolist(), peaks=list(range(n)))


if __name__ == "__main__":
    city = json.loads(Path(sys.argv[1]).read_text())
    Path(sys.argv[2]).write_text(json.dumps(design(city)))
