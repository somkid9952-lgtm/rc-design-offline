# -*- coding: utf-8 -*-
"""Linear 3D frame (space frame, 6 DOF per node) for checking the whole building at once.
Units kg, m.  Elements: E, G, A, Iy (bending in the local x-z plane), Iz (local x-y plane), J ; optional end releases.
Local axes: x = n1 → n2 ; horizontal members: y = Zg × x (horizontal), z = x × y (up) ; vertical members: y = Xg, z = Yg.
Loads per case: nodal [Fx, Fy, Fz, Mx, My, Mz] (global) and uniform element loads given in GLOBAL kg/m (wx, wy, wz).
solve() returns displacements and, per element, the end forces in local axes (forces of the nodes on the element) and
internal values that callers need: axial N (compression +), torsion, end moments, sagging moment at the middle (vertical plane)."""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


def _axes(p1, p2):
    x = np.asarray(p2, float) - np.asarray(p1, float); L = float(np.linalg.norm(x)); x /= L
    if abs(x[2]) > 0.999:
        y = np.array([1.0, 0.0, 0.0]); z = np.cross(x, y); z /= np.linalg.norm(z); y = np.cross(z, x)
    else:
        y = np.cross([0.0, 0.0, 1.0], x); y /= np.linalg.norm(y); z = np.cross(x, y)
    return L, np.vstack([x, y, z])


def _k_local(E, G, A, Iy, Iz, J, L, Asy=0.0, Asz=0.0):
    """Asy / Asz > 0: shear areas along local y / z → Timoshenko (shear deformation) terms, used for wall legs"""
    k = np.zeros((12, 12))
    a = E * A / L; t = G * J / L
    k[0, 0] = k[6, 6] = a; k[0, 6] = k[6, 0] = -a
    k[3, 3] = k[9, 9] = t; k[3, 9] = k[9, 3] = -t
    py = 12 * E * Iz / (G * Asy * L * L) if Asy > 0 else 0.0; pz = 12 * E * Iy / (G * Asz * L * L) if Asz > 0 else 0.0
    z1, z2, z3, z4 = 12 * E * Iz / L ** 3 / (1 + py), 6 * E * Iz / L ** 2 / (1 + py), (4 + py) * E * Iz / L / (1 + py), (2 - py) * E * Iz / L / (1 + py)
    for (i, j, v) in ((1, 1, z1), (1, 5, z2), (1, 7, -z1), (1, 11, z2), (5, 5, z3), (5, 7, -z2), (5, 11, z4), (7, 7, z1), (7, 11, -z2), (11, 11, z3)):
        k[i, j] = k[j, i] = v
    y1, y2, y3, y4 = 12 * E * Iy / L ** 3 / (1 + pz), 6 * E * Iy / L ** 2 / (1 + pz), (4 + pz) * E * Iy / L / (1 + pz), (2 - pz) * E * Iy / L / (1 + pz)
    for (i, j, v) in ((2, 2, y1), (2, 4, -y2), (2, 8, -y1), (2, 10, -y2), (4, 4, y3), (4, 8, y2), (4, 10, y4), (8, 8, y1), (8, 10, y2), (10, 10, y3)):
        k[i, j] = k[j, i] = v
    return k


def _fef(wl, L):
    """fixed-end forces (equivalent nodal loads) of a uniform load wl = (wx, wy, wz) in local axes"""
    wx, wy, wz = wl
    return np.array([wx * L / 2, wy * L / 2, wz * L / 2, 0.0, -wz * L * L / 12, wy * L * L / 12,
                     wx * L / 2, wy * L / 2, wz * L / 2, 0.0, wz * L * L / 12, -wy * L * L / 12])


def _condense(k, f, rel):
    """static condensation of released local DOFs (rel = list of indices) ; returns k*, f* and the recovery data"""
    if not rel: return k, f, None
    r = [i for i in range(12) if i not in rel]; c = list(rel)
    kcc = k[np.ix_(c, c)]; kcr = k[np.ix_(c, r)]; kci = np.linalg.pinv(kcc)
    ks = np.zeros_like(k); fs = np.zeros_like(f)
    ks[np.ix_(r, r)] = k[np.ix_(r, r)] - k[np.ix_(r, c)] @ kci @ kcr
    fs[r] = f[r] - k[np.ix_(r, c)] @ kci @ f[c]
    return ks, fs, (r, c, kci, kcr)


# plate bending elements (analysis option FEM: floor slabs with the beams): 4-node rectangular Kirchhoff ACM plates (flatfem._elem)
# lying in a horizontal plane ; plate dofs (w down, w,x, w,y) ↔ frame dofs: w = −uz, w,x = ry, w,y = −rx (right-hand rotations)
_PMAP = ((2, -1.0), (4, 1.0), (3, -1.0))


def _plate(pl):
    from flatfem import _elem
    A, Ku, fq, Db = _elem(pl["a"], pl["b"])
    T = np.zeros((12, 24))
    for k in range(4):
        for j, (g, sgn) in enumerate(_PMAP): T[3 * k + j, 6 * k + g] = sgn
    return dict(A=A, K=T.T @ (pl["D"] * Ku) @ T, fq=T.T @ fq, T=T, Db=Db, dof=[6 * n + i for n in pl["n"] for i in range(6)])


def plate_moments(pl, pr, U):
    """moments per unit width (kg·m/m, sagging +) at the 4 corners and the centre: rows [mx, my, mxy] ; mx bends in x (spans along x)"""
    from flatfem import _Pk
    c = pr["A"] @ (pr["T"] @ U[pr["dof"]]); out = []
    for (x, y) in ((0, 0), (pl["a"], 0), (pl["a"], pl["b"]), (0, pl["b"]), (pl["a"] / 2, pl["b"] / 2)):
        out.append(-pl["D"] * (pr["Db"] @ (_Pk(x, y) @ c)))
    return np.array(out)


def solve(nodes, elems, supports, cases, diaph=None, plates=None):
    """nodes: [(x, y, z)] ; elems: [dict(n1, n2, E, G, A, Iy, Iz, J, rel=[local dof idx released], Asy, Asz optional)] ;
    supports: {node: [6 bools fixed]} ; cases: {name: dict(nodal={node: [6]}, elem={ei: (wx, wy, wz) global})} ;
    diaph: [dict(m=master node, s=[slave nodes])] rigid floor diaphragms (master–slave): ux_s = ux_m − θ(y_s − y_m), uy_s = uy_m + θ(x_s − x_m), rz_s = θ"""
    nn = len(nodes); nd = 6 * nn
    pre = []
    rows, cols_, vals = [], [], []
    for e in elems:
        L, R = _axes(nodes[e["n1"]], nodes[e["n2"]]); T = np.kron(np.eye(4), R)
        k = _k_local(e["E"], e["G"], e["A"], e["Iy"], e["Iz"], e["J"], L, e.get("Asy", 0.0), e.get("Asz", 0.0))
        ks, _, rec = _condense(k, np.zeros(12), e.get("rel") or [])
        kg = T.T @ ks @ T; dof = [6 * e["n1"] + i for i in range(6)] + [6 * e["n2"] + i for i in range(6)]
        for a in range(12):
            for b in range(12):
                if kg[a, b] != 0.0: rows.append(dof[a]); cols_.append(dof[b]); vals.append(kg[a, b])
        pre.append(dict(L=L, R=R, T=T, k=k, rec=rec, dof=dof))
    ppre = []
    for pl in (plates or []):                                       # slab plates (n = 4 corner nodes: (x0,y0) (x1,y0) (x1,y1) (x0,y1))
        pr = _plate(pl); ppre.append(pr); kg = pr["K"]; dof = pr["dof"]
        for a in range(24):
            for b in range(24):
                if kg[a, b] != 0.0: rows.append(dof[a]); cols_.append(dof[b]); vals.append(kg[a, b])
    K0 = sp.csr_matrix((vals, (rows, cols_)), shape=(nd, nd))
    # rigid diaphragms: U = Tm · U' (slave ux, uy, rz written through the master's) ; K' = Tmᵀ K Tm, F' = Tmᵀ F
    Tm = None; dep = np.zeros(nd, bool)
    if diaph:
        tr, tc, tv = list(range(nd)), list(range(nd)), [1.0] * nd
        keep = np.ones(nd, bool)
        for d_ in diaph:
            m = d_["m"]; xm, ym = nodes[m][0], nodes[m][1]
            for s_ in d_["s"]:
                if s_ == m: continue
                dx, dy = nodes[s_][0] - xm, nodes[s_][1] - ym
                for i, terms in ((0, ((0, 1.0), (5, -dy))), (1, ((1, 1.0), (5, dx))), (5, ((5, 1.0),))):
                    r = 6 * s_ + i; keep[r] = False; dep[r] = True
                    for j, v in terms: tr.append(r); tc.append(6 * m + j); tv.append(v)
        for r in np.where(~keep)[0]: tv[r] = 0.0            # the identity entry of a dependent dof is dropped
        Tm = sp.csr_matrix((tv, (tr, tc)), shape=(nd, nd))
        K = (Tm.T @ K0 @ Tm).tocsr()
    else: K = K0
    fixed = np.zeros(nd, bool)
    for n, f6 in supports.items():
        for i in range(6):
            if f6[i] and not dep[6 * n + i]: fixed[6 * n + i] = True
    fixed |= dep
    # nodes with no rotational stiffness at all (e.g. only pinned members) : restrain the free rotations to avoid singularity
    diag = K.diagonal()
    for i in range(nd):
        if diag[i] == 0.0: fixed[i] = True
    free = np.where(~fixed)[0]; Kff = K[free][:, free].tocsc(); lu = spla.splu(Kff)
    out = {}
    for name, cs in cases.items():
        F = np.zeros(nd); fe_loc = {}
        for n, v in (cs.get("nodal") or {}).items(): F[6 * n:6 * n + 6] += np.asarray(v, float)
        for ei, wg in (cs.get("elem") or {}).items():
            pr = pre[ei]; wl = pr["R"] @ np.asarray(wg, float); fe = _fef(wl, pr["L"])
            _, fs, _ = _condense(pr["k"], fe, elems[ei].get("rel") or [])
            F[pr["dof"]] += pr["T"].T @ fs; fe_loc[ei] = (fe, wl)
        for pi, q in (cs.get("plate") or {}).items():                # pressure q (kg/m², down +) on plate pi
            F[ppre[pi]["dof"]] += q * ppre[pi]["fq"]
        Fr = (Tm.T @ F) if Tm is not None else F
        U = np.zeros(nd); U[free] = lu.solve(Fr[free])
        if Tm is not None: U = Tm @ U
        res = []
        for ei, e in enumerate(elems):
            pr = pre[ei]; d = pr["T"] @ U[pr["dof"]]; fe, wl = fe_loc.get(ei, (np.zeros(12), np.zeros(3)))
            if pr["rec"]:
                r, c, kci, kcr = pr["rec"]; d = d.copy(); d[c] = kci @ (fe[c] - kcr @ d[r])
            f = pr["k"] @ d - fe                                   # forces of the nodes on the element (local)
            L = pr["L"]
            # vertical-plane bending (about local y): sagging + ; Mstart = f[4], Mend = -f[10] in the beam sign convention
            M0, M1 = f[4], -f[10]; Mm = (M0 + M1) / 2 - wl[2] * L * L / 8
            Mz0, Mz1 = -f[5], f[11]
            res.append(dict(N=f[0], T=-f[3], M0=M0, M1=M1, Mm=Mm, Mz0=Mz0, Mz1=Mz1, V0=f[2], f=f, d=d))
        Rv = K0 @ U - F                                            # support reactions (global) at the held dofs
        rn = sorted(int(n) for n, v in supports.items() if any(v))
        out[name] = dict(U=U, el=res, R={n: [float(Rv[6 * n + i]) if supports[n][i] else 0.0 for i in range(6)] for n in rn},
                         pl=[plate_moments(pl, ppre[pi], U) for pi, pl in enumerate(plates or [])])
    return out
