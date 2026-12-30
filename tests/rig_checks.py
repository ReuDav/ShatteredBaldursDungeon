"""Shared by the model tests: do the limbs of a jointed creature hang together?"""
import numpy as np


def loose_joints(mesh, tolerance=0.02):
    """``(bone, nearest bone above it, gap)`` for every part that floats beside its body."""
    rig, verts = mesh.rig, np.array(mesh.vertices)
    out = []
    for index, name in enumerate(rig.names):
        above = rig.parent[index]
        while above > 0 and not (rig.owner == above).any():
            above = rig.parent[above]
        mine, body = verts[rig.owner == index], verts[rig.owner == above]
        if above < 0 or not len(mine) or not len(body):
            continue
        gap = max(0.0, float(np.maximum(mine.min(0) - body.max(0), body.min(0) - mine.max(0)).max()))
        if gap > tolerance:
            out.append((name, rig.names[above], round(gap, 3)))
    return out


def bones(mesh):
    """The names of the bones that carry a part."""
    return {mesh.rig.names[i] for i in set(mesh.rig.owner.tolist())}
