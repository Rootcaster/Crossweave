"""What an animation moves: the fabric and the skin of the result, with the weights of the pack."""
import numpy as np
from . import bodies, project


def worn(s, shape_name, X, quick):
    """What an animation moves: {part: (points, names of the bones, weights)}, the skin, and whether this skin is the one of the pack."""
    kept = s.T.__dict__.setdefault('worn', {}); r = {}
    for p in s.T.part_list:       # an edit changes one part: the others are not computed again
        x = X[p.id]; k = kept.get((p.id, shape_name))
        if k is None or not np.array_equal(k[0], x): k = kept[p.id, shape_name] = x, *(project._follow_body(s.T, p, shape_name, x) or (list(p.bone_weights), np.stack(list(p.bone_weights.values()), 1)))
        r[p.id] = k
    return r, worn_skin(s, shape_name, X, quick), not quick or s.T.keeps_skin


def worn_skin(s, shape_name, X, quick):
    """Skin of the result with its weights: [(points, triangles, names of the bones, weights)]. quick: with the skin that nobody can see at rest, which the pack does not contain."""
    T = s.T; whole = T.goal_pieces(shape_name); r = []
    for j, pl in enumerate(bodies.PLACES + bodies.JEWELS):
        if pl not in s.choice:
            if j < 4 and not project._carried(T, j): r.append((whole[j]['P'], whole[j]['T'], list(whole[j]['bone_names']), whole[j]['W']))
        elif T.keeps_skin:
            for i, x in project.moved_skin(s, pl, shape_name, X).items(): m = T.raw_models[pl][0][i]; r.append((x, m.tris, *(project._skin_weights(T, m, x, shape_name) or (m.bones, m.weights()))))
        elif T.skins.get(pl) is not None: r += [(m.P, m.tris, m.bones, m.weights()) for m in project._new_skin(s, pl, shape_name, X, {}, quick)]
    return r
