"""Cut the bear into sewing-pattern pieces, flatten each one and pack them into a square."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from numba import njit
from scipy import ndimage
from scipy.fft import irfft2, rfft2
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import factorized

PACK = 512
SPIN = -1  # pieces are already flipped for V down, so they wind clockwise


def neighbours(faces):
    """Pairs of faces that share an edge."""
    edge = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    owner = np.tile(np.arange(len(faces)), 3)
    order = np.lexsort((edge[:, 1], edge[:, 0]))
    edge, owner = edge[order], owner[order]
    same = np.all(edge[1:] == edge[:-1], axis=1)
    return np.column_stack([owner[:-1][same], owner[1:][same]])


def label(bear, xyz, faces, normals):
    """Name of the pattern piece every triangle belongs to."""
    c = xyz[faces].mean(1)
    d = bear.parts(c)
    head = np.minimum(np.minimum(d["skull"], d["muzzle"]), d["nose"])
    part = np.argmin([d["torso"], head, d["ear"], d["arm"], d["leg"], d["tail"]], axis=0)
    n = normals[faces].mean(1)
    out = []
    for i, p, normal in zip(part, c, n):
        side = "L" if p[0] > 0 else "R"
        q = np.array([abs(p[0]), p[1], p[2]])
        if i == 0:
            out.append("torso-front" if p[1] < 0.3 else f"torso-{side}-back")
        elif i == 1:
            out.append("head-front" if p[1] < 0.3 else "head-back")
        elif i == 2:
            out.append(f"ear-{side}-front" if normal[1] < 0 else f"ear-{side}-back")
        elif i == 3:
            out.append(f"arm-{side}-{'a' if (q - bear.elbow) @ bear.arm_plane > 0 else 'b'}")
        elif i == 4 and normal[2] < -0.75 and p[2] < 2:
            out.append(f"sole-{side}")
        elif i == 4:
            out.append(f"leg-{side}-{'a' if q[0] > bear.leg[1][0] else 'b'}")
        else:
            out.append(f"tail-{side}")

    pairs = neighbours(faces)
    near = [[] for _ in faces]
    for a, b in pairs:
        near[a].append(b)
        near[b].append(a)
    for _ in range(40):
        before = list(out)
        for i, others in enumerate(near):  # smooth teeth along the cut
            name, votes = Counter(out[o] for o in others).most_common(1)[0]
            if votes >= 2:
                out[i] = name
        kind = np.array(out)
        for name in np.unique(kind):  # hand stray islands to whatever surrounds them
            ids = np.flatnonzero(kind == name)
            back = np.full(len(faces), -1)
            back[ids] = np.arange(len(ids))
            inner = back[pairs[(back[pairs] >= 0).all(1)]]
            graph = coo_matrix((np.ones(len(inner)), inner.T), (len(ids),) * 2)
            comp = connected_components(graph, False)[1]
            sizes = np.bincount(comp)
            for k in np.flatnonzero(np.arange(len(sizes)) != sizes.argmax()):
                island = ids[comp == k]
                border = Counter(out[o] for i in island for o in near[i] if out[o] != name)
                for i in island:
                    out[i] = border.most_common(1)[0][0]
        if before == out:
            break
    return np.array(out)


def laplacian(a, b, w, n):
    m = coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr()
    return (diags(np.asarray(m.sum(1)).ravel()) - m).tocsr()


def flatten(xyz, faces):
    """As-rigid-as-possible flattening of one disc, started from a circular Tutte map."""
    ids, f = np.unique(faces, return_inverse=True)
    f = f.reshape(-1, 3)
    p = xyz[ids]
    n = len(p)
    half = {(int(a), int(b)) for t in f for a, b in zip(t, np.roll(t, -1))}
    after = {a: b for a, b in half if (b, a) not in half}
    loop = [min(after)]
    while after[loop[-1]] != loop[0]:
        loop.append(after[loop[-1]])
        if len(loop) > n:
            raise ValueError("pattern piece edge is tangled")
    if len(loop) != len(after) or n - len({tuple(sorted(e)) for e in half}) + len(f) != 1:
        raise ValueError(f"pattern piece is not a disc: {len(loop)} of {len(after)} edge points")
    length = np.linalg.norm(p[np.roll(loop, -1)] - p[loop], axis=1)
    angle = 2 * np.pi * np.cumsum(length) / length.sum()
    e1, e2 = p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]
    double = np.linalg.norm(np.cross(e1, e2), axis=1)
    radius = np.sqrt(double.sum() / 2 / np.pi)
    a = f.T.ravel()
    b = f[:, [1, 2, 0]].T.ravel()
    ring = np.zeros(n, bool)
    ring[loop] = True
    free = np.flatnonzero(~ring)
    uv = np.zeros((n, 2))
    uv[loop] = radius * np.column_stack([np.cos(angle), np.sin(angle)])
    even = laplacian(a, b, np.ones(len(a)), n)
    solve = factorized(even[free][:, free].tocsc())
    rhs = -(even[free][:, loop] @ uv[loop])
    uv[free] = np.column_stack([solve(rhs[:, i]) for i in range(2)])

    # Each triangle laid flat on its own, then stitched back with local rotations.
    x = np.linalg.norm(e1, axis=1)
    flat = np.zeros((len(f), 3, 2))
    flat[:, 1, 0], flat[:, 2, 0], flat[:, 2, 1] = x, np.sum(e1 * e2, axis=1) / x, double / x
    cot = np.zeros((len(f), 3))
    for i in range(3):
        u, v = flat[:, i] - flat[:, (i + 2) % 3], flat[:, (i + 1) % 3] - flat[:, (i + 2) % 3]
        cot[:, i] = np.clip(np.sum(u * v, axis=1) / double, 0.05, 20)
    solve = factorized(laplacian(a, b, cot.T.ravel(), n)[1:, 1:].tocsc())
    side = np.stack([flat[:, (i + 1) % 3] - flat[:, i] for i in range(3)], axis=1)
    for _ in range(120):
        now = np.stack([uv[f[:, (i + 1) % 3]] - uv[f[:, i]] for i in range(3)], axis=1)
        cov = np.einsum("fi,fia,fib->fab", cot, now, side)
        c, s = cov[:, 0, 0] + cov[:, 1, 1], cov[:, 1, 0] - cov[:, 0, 1]
        turn = np.stack([np.stack([c, -s], -1), np.stack([s, c], -1)], 1) / (np.hypot(c, s) + 1e-12)[:, None, None]
        goal = np.einsum("fab,fib->fia", turn, side) * cot[:, :, None]
        rhs = np.zeros((n, 2))
        for i in range(3):
            np.add.at(rhs, f[:, (i + 1) % 3], goal[:, i])
            np.add.at(rhs, f[:, i], -goal[:, i])
        uv = np.r_[np.zeros((1, 2)), np.column_stack([solve(rhs[1:, k]) for k in range(2)])]
    corner = uv[f]
    q, r = corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0]
    folded = q[:, 0] * r[:, 1] - q[:, 1] * r[:, 0] <= 0
    if folded.any():
        raise ValueError(f"{folded.sum()} of {len(f)} triangles folded over while flattening")
    return corner


@njit(cache=True)
def stamp(tri, rows, cols):
    """Every cell of a small grid that the 2D triangles come within a cell of."""
    out = np.zeros((rows, cols), np.bool_)
    for n in range(len(tri)):
        x0, y0, x1, y1, x2, y2 = tri[n, 0, 0], tri[n, 0, 1], tri[n, 1, 0], tri[n, 1, 1], tri[n, 2, 0], tri[n, 2, 1]
        edges = ((x0, y0, x1 - x0, y1 - y0), (x1, y1, x2 - x1, y2 - y1), (x2, y2, x0 - x2, y0 - y2))
        for v in range(max(0, int(min(y0, y1, y2)) - 1), min(rows, int(max(y0, y1, y2)) + 2)):
            for u in range(max(0, int(min(x0, x1, x2)) - 1), min(cols, int(max(x0, x1, x2)) + 2)):
                inside = True
                for x, y, a, b in edges:
                    if (a * (v + 0.5 - y) - b * (u + 0.5 - x)) * SPIN < -0.75 * np.sqrt(a * a + b * b):
                        inside = False
                if inside:
                    out[v, u] = True
    return out


def pack(charts):
    """Largest common scale at which every piece fits, with a gap for mipmaps."""
    names = sorted(charts, key=lambda k: -np.ptp(charts[k], axis=(0, 1)).prod())
    turned = {}
    for name in names:
        turned[name] = []
        for a in np.deg2rad(np.arange(0, 360, 45)):
            v = charts[name] @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
            turned[name].append(v - v.min((0, 1)))

    def attempt(scale):
        used = np.zeros((PACK, PACK), np.float32)
        placed = {}
        for name in names:
            taken = rfft2(used)

            def place(v):
                v = v * scale + 3
                size = np.ceil(v.max((0, 1))[::-1]).astype(int) + 4
                if max(size) > PACK:
                    return None
                mask = ndimage.binary_dilation(stamp(v, *size), iterations=1).astype(np.float32)
                clash = irfft2(taken * np.conj(rfft2(mask, used.shape)), used.shape)
                rows, cols = np.nonzero(clash[:PACK - size[0] + 1, :PACK - size[1] + 1] < 0.4)
                if not len(rows):
                    return None
                cost = np.maximum(rows + size[0], cols + size[1]) * 1000 + rows + cols
                i = cost.argmin()
                return cost[i], rows[i], cols[i], mask, v

            spots = [s for s in pool.map(place, turned[name]) if s]
            if not spots:
                return None
            _, y, x, mask, v = min(spots, key=lambda s: s[0])
            used[y:y + mask.shape[0], x:x + mask.shape[1]] += mask
            placed[name] = (v + [x, y]) / PACK
        return placed

    area = sum(np.abs(np.linalg.det(c[:, 1:] - c[:, :1])).sum() / 2 for c in charts.values())
    full = PACK / np.sqrt(area)
    lo, hi, result = 0.5 * full, 0.95 * full, None
    with ThreadPoolExecutor(8) as pool:
        for _ in range(6):
            mid = (lo + hi) / 2
            trial = attempt(mid)
            if trial:
                lo, result = mid, trial
            else:
                hi = mid
    return result, lo * 2048 / PACK


def unwrap(xyz, faces, labels, zoom):
    """UV per triangle corner, V running down the picture, and the texture pixels per inch."""
    charts = {}
    for name in np.unique(labels):
        try:
            charts[name] = flatten(xyz, faces[labels == name]) * zoom(name) * [1, -1]
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
    placed, density = pack(charts)
    corners = np.zeros((len(faces), 3, 2))
    for name, uv in placed.items():
        corners[labels == name] = uv
    return corners, density
