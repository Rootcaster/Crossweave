"""Bodies: reading the male body to start from and the female body to arrive at, matching them and continuous deformation field."""
import functools, hashlib, json, re, shutil, struct
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from . import config, geo, hktag, known_bodies, mdl, sqpack
from .config import DATA
from .known_bodies import family_of
from .language import txt
PLACES = ('top', 'dwn', 'glv', 'sho'); JEWELS = ('ear', 'nek', 'wrs', 'ril', 'rir')       # jewels: many mods use these slots for a jacket, a belt or sleeves
NAILS = re.compile(r'b0001_\w*(nail|finger|toe|claw|accent)', re.I)
BARE = re.compile(r'b0001_(?!\w*(pube|pierc|nail|finger|toe|claw|accent|trans|bra|undies|chain|ring|hair))\w+\.mtrl$', re.I)       # the skin itself, not what a body adds to it
menu_order = list
REGIONS = ('torso', 'armL', 'armR', 'legL', 'legR', 'footL', 'footR', 'handL', 'handR') + tuple(f'{d}{c}' for c in 'LR' for d in ('oya', 'hito', 'naka', 'kusu', 'ko')) + ('skirt',)


def region_of(bone_names):
    """Body region driven by a bone."""
    c = 'L' if bone_names.endswith('_l') else 'R'
    if bone_names.startswith('iv_asi') or bone_names in (f'j_asi_d_{c.lower()}', f'j_asi_e_{c.lower()}'): return 'foot' + c
    for d in ('oya', 'hito', 'naka', 'kusu', 'ko'):
        if re.match(rf'(j|iv)_{d}_', bone_names) and bone_names[-2:] in ('_l', '_r'): return d + c
    if bone_names.startswith('j_sk_'): return 'skirt'
    if bone_names.startswith(('j_asi', 'n_hizasoubi', 'iv_daitai')): return 'leg' + c
    if re.match(r'j_te_|n_hte|n_buki_', bone_names): return 'hand' + c
    if re.match(r'j_ude|n_hhiji|n_hijisoubi|n_kataarmor|iv_nitoukin', bone_names): return 'arm' + c
    return 'torso'


def regions(W, bone_names):
    G = np.zeros((len(W), len(REGIONS)))
    for k, o in enumerate(bone_names): G[:, REGIONS.index(region_of(o))] += W[:, k]
    j = G[:, -1:]; G[:, 0:1] += j * .4; G[:, 3:5] += j * .5; G = G[:, :-1]
    return G / np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-9)


def neighbour_regions(G):
    """Extend each region to the ones touching it (hips and thigh, arm and hand...), never from one side to the other."""
    M = np.eye(len(REGIONS) - 1); i = REGIONS.index
    for c in 'LR':
        for a, b in (('torso', 'leg' + c), ('torso', 'arm' + c), ('leg' + c, 'foot' + c), ('arm' + c, 'hand' + c), *(('hand' + c, d + c) for d in ('oya', 'hito', 'naka', 'kusu', 'ko'))): M[i(a), i(b)] = M[i(b), i(a)] = .5
    return G @ M


# ---------- skeletons
def _skeleton(data):
    hk = struct.unpack_from('<I', data, 12)[0] if data[4:8] != b'0021' else struct.unpack_from('<H', data, 10)[0]
    sk = hktag.parse(data[hk:]).find('hkaSkeleton')[0]; part_names = [b['name'] for b in sk['bones']]; par = list(sk['parentIndices']); M = []
    for i, r in enumerate(sk['referencePose']):
        x, y, z, w = r[4:8]; R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4); m[:3, :3] = R * np.array(r[8:11]); m[:3, 3] = r[:3]; M.append(M[par[i]] @ m if par[i] >= 0 else m)
    return part_names, par, np.array(M)


def layout_of(mat):
    """Texture layout of a skin material: two bodies that share it can be compared point by point."""
    m = re.search(r'b0001_(\w+)\.mtrl$', mat.lower()); return m[1] if m else ''


def skin_meshes(ms):
    """Meshes of the bare skin in a model."""
    ms = [m for m in ms if m.vc and len(m.tris) and BARE.search(m.mat)]
    if not ms: return []
    k = layout_of(max(ms, key=lambda m: m.vc).mat); return [_one_nail_shape(m) for m in ms if layout_of(m.mat) == k]


def _one_nail_shape(m):
    """Some hands carry every nail shape at once, and the game hides all but one: a glove fitted on all of them has crushed fingertips. Only the short ones stay, always shown."""
    shape = lambda at: next((a for a in at if a.startswith('atrx_nm_')), None); every = [x for _, _, at in m.subs if (x := shape(at))]
    if len(set(every)) < 2: return m
    one = 'atrx_nm_short' if 'atrx_nm_short' in every else every[0]; keep = np.ones(len(m.tris), bool)
    for a, n, at in m.subs: keep[a:a + n] = shape(at) in (None, one)
    m = m.copy(); m.keep_tris(keep); m.subs = [(a, n, [x for x in at if not x.startswith(('atrx_nm_', 'atrx_nt_'))]) for a, n, at in m.subs if n]; return mdl.compact(m)


def join(ms):
    """One mesh out of several: points, triangles, weights and texture coordinates."""
    bone_names = sorted({b for m in ms for b in m.bones}); n = 0; T = []
    for m in ms: T.append(m.tris + n); n += m.vc
    return dict(P=np.concatenate([m.P for m in ms]), T=np.concatenate(T), W=np.concatenate([m.weights(bone_names) for m in ms]), bone_names=bone_names, UV=np.concatenate([m.UV for m in ms]))


def read_skin(raw_model):
    """Bare skin of a model, or None."""
    ms = skin_meshes(mdl.read(raw_model)[0]); return dict(join(ms), layout=layout_of(ms[0].mat)) if ms else None


def merge(parts):
    bone_names = sorted({o for p in parts for o in p['bone_names']}); n = 0; T = []; W = []
    for p in parts:
        T.append(p['T'] + n); n += len(p['P']); w = np.zeros((len(p['P']), len(bone_names))); w[:, [bone_names.index(o) for o in p['bone_names']]] = p['W']; W.append(w)
    return dict(P=np.concatenate([p['P'] for p in parts]), T=np.concatenate(T), W=np.concatenate(W), bone_names=bone_names, UV=np.concatenate([p['UV'] for p in parts]))


def _save(f, p): np.savez_compressed(f, P=p['P'].astype('f4'), T=p['T'].astype('i4'), W=p['W'].astype('f4'), bone_names=p['bone_names'], UV=p['UV'].astype('f4'), layout=p['layout'])
def _load(f):
    with np.load(f) as d: return dict(P=d['P'].astype(float), T=d['T'].astype(int), W=d['W'].astype(float), bone_names=[str(x) for x in d['bone_names']], UV=d['UV'].astype(float), layout=str(d['layout']))


# ---------- preparation: the bodies are found by their name, then checked by their contents
MODEL = re.compile(r'^chara/equipment/e0000/model/c(0101|0201)e0000_(top|dwn|glv|sho)\.mdl$')
UNDERWEAR = re.compile(r'c0101e0000_dwn', re.I); NO_TEXTURE = .002       # a corner of the skin texture that no body uses


class _Mod:
    """A mod of the Penumbra folder, or a .pmp file."""
    def __init__(self, path):
        self.path = Path(path); self.z = None if self.path.is_dir() else ZipFile(self.path); names = {n.lower(): n for n in self.z.namelist()} if self.z else {}
        def js(n): return json.loads((self.z.read(names[n]) if self.z else (self.path / n).read_bytes()).decode('utf-8-sig'))
        self.meta = js('meta.json'); self.name = self.meta.get('Name') or self.path.stem; self.real = names
        if self.meta.get('FileVersion') == 4: groups = [self.meta.get('DefaultData') or {}] + (self.meta.get('Groups') or [])
        else:
            l = [n for n in names if re.fullmatch(r'group_[^/]+\.json', n)] if self.z else [f.name for f in self.path.glob('group_*.json')]; groups = []
            for n in ['default_mod.json', *sorted(l)]:
                try: groups.append(js(n))
                except (OSError, ValueError, KeyError): pass
        self.models = []
        for g in groups:
            if not isinstance(g, dict): continue
            part = ''       # some authors separate the options of one group with empty ones used as titles: “--- HIP DIPS ---”
            for o in [g, *(g.get('Options') or []), *(g.get('Containers') or [])]:
                n = o.get('Name') or ''
                if (t := re.fullmatch(r'\W{2,}\s*(\w.*?)\s*\W{2,}', n)) and not o.get('Files'): part = t[1].capitalize()
                self.models += [(m[1], m[2], part or g.get('Name') or '', n, v.replace('\\', '/')) for k, v in (o.get('Files') or {}).items() if (m := MODEL.search(k.lower().replace('\\', '/')))]
        self.models.sort(key=lambda x: not x[3])       # the same file with and without the name of an option: the name is kept
    def read(self, n):
        if self.z: return self.z.read(self.real[n.lower()])
        f = self.path / n
        if not f.exists():       # names written by Windows: the case may differ on disk
            f = self.path
            for part in n.split('/'): f = next((x for x in f.iterdir() if x.name.lower() == part.lower()), f / part)
        return f.read_bytes()


def _version(path): m = re.search(r'-(\d+)\.(\d+)\.(\d+)', path.name); return tuple(map(int, m.groups())) if m else (0, 0, 0)
def _bare(ms): return bool(skin_meshes(ms)) and all(re.search('b0001_|pierc|pube', m.mat.lower()) for m in ms if m.vc and len(m.tris))


def _whole_legs(ms):
    """Male legs with their underwear: the skin has a hole there, and trousers lie on that shape."""
    p = join([*skin_meshes(ms), *(u := [m for m in ms if m.vc and len(m.tris) and UNDERWEAR.search(m.mat)])]); n = sum(m.vc for m in u)
    if n: p['UV'] = p['UV'].copy(); p['UV'][-n:] = NO_TEXTURE       # drawn on another texture: never compared with the skin
    return p


def read_body(mod, family=None):
    """Pieces of the body in a mod, or [] if this mod is not one of the known bodies."""
    family = family or family_of(mod.name)
    if family is None: return []
    race, target = known_bodies.race_of(family), known_bodies.is_target(family); seen = {}; r = []; bare = False
    for c, place, group, option, n in mod.models:
        if c != race: continue
        try: raw = mod.read(n)
        except (OSError, KeyError): continue
        h = hashlib.md5(raw).hexdigest()
        if h in seen: continue
        seen[h] = 1
        try: ms = mdl.read(raw)[0]; s = skin_meshes(ms); p = (_whole_legs(ms) if place == 'dwn' and not target else join(s)) if s else None
        except Exception: continue
        if p is None or len(p['P']) < 800: continue
        p['layout'] = layout_of(s[0].mat); naked = _bare(ms); bare |= place == 'top' and naked; r.append((place, group, '-' if re.fullmatch(r'(install|on|enabled?|yes)', option.strip(), re.I) else option or group, naked, p, raw))
    if not target and (dressed := [x for x in r if x[0] == 'dwn' and re.search(r'\bsfw\b', x[2], re.I)]): r = [x for x in r if x[0] != 'dwn'] + dressed       # clothes are made on the legs in underwear
    same = [(p, o) for p, _, o, *_ in r]       # two groups may use the same option names: hips of two shapes, for example
    return [(p, g, f'{o} ({g})' if g and g != o and same.count((p, o)) > 1 else o, *x) for p, g, o, *x in r] if bare else []


def _write_body(folder, index, family, pieces, source):
    known = {(e['place'], e['hash']) for e in index}
    for place, group, option, naked, p, raw in pieces:
        h = hashlib.md5(np.round(p['P'], 4).tobytes() + np.round(p['W'], 2).tobytes()).hexdigest()[:12]
        if (place, h) in known: continue
        known.add((place, h)); f = f'{place}_{h}'; _save(folder / (f + '.npz'), p); (folder / (f + '.mdl')).write_bytes(raw); index.append(dict(file=f, place=place, hash=h, family=family, title=option, group=group, naked=naked, layout=p['layout'], source=source, target=known_bodies.is_target(family)))


def _skeletons():
    """Resting place of every bone, for a man and for a woman: the same bones, elsewhere."""
    r = {}
    for c in ('c0101', 'c0201'):
        b = sqpack.read(f'chara/human/{c}/skeleton/base/b0001/skl_{c}b0001.sklb')
        if b is None: raise ValueError(txt('The game folder does not contain the expected skeletons.'))
        n, p, M = _skeleton(b); r |= {c + '_n': n, c + '_p': p, c + '_M': M}
    return r


def run_setup(mods, game_dir, say=print):
    """Copy what is needed from the bodies installed on the user's computer into app_data/. Nothing is shipped with the program."""
    given = str(mods).strip(); mods = Path(mods); DATA.mkdir(parents=True, exist_ok=True); sqpack.ROOT = str(Path(game_dir) / 'game/sqpack/ffxiv') + '/'; sqpack._idx.clear()
    if not Path(sqpack.ROOT).is_dir(): raise ValueError(txt('This is not the game folder: it must contain “game”.'))
    if not given or not mods.is_dir(): raise ValueError(_not_found(known_bodies.SOURCES + ['']))
    new = DATA / 'preparing'       # everything is read there first: a failure leaves the bodies in use untouched
    if new.exists(): shutil.rmtree(new)
    new.mkdir(); np.savez(new / 'skeletons.npz', **_skeletons()); index = []; found = {}; added = [e for e in catalogue_index() if e.get('added')]
    for d in sorted(mods.iterdir()):
        if not d.is_dir() or not (d / 'meta.json').is_file(): continue
        try: m = _Mod(d); r = read_body(m)
        except (OSError, ValueError, KeyError): continue
        if r: found.setdefault(family_of(m.name), []).append((len({x[0] for x in r}), _version(d), d.stat().st_mtime, d.name, r))
    for name in (k[0] for k in known_bodies.KNOWN if k[0] in found):
        *_, d, r = max(found[name], key=lambda x: x[:3]); _write_body(new, index, name, r, d); say(f'{name} : {d}')       # an outfit may carry the name of its body, and some skin: the most complete, then the latest version
    for e in added:
        for x in ('.npz', '.mdl'): shutil.copy2(DATA / 'bodies' / (e['file'] + x), new / (e['file'] + x))
        if all(e['file'] != k['file'] for k in index): index.append(e)
    _check_complete(index); (new / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding='utf-8'); _activate(new); say(txt('{n} bodies ready', n=len({e['family'] for e in index}))); return len(index)


def _check_complete(index):
    """The male body and at least one female body, each part of them once."""
    have = {e['family'] for e in index}; absent = [f for f in known_bodies.SOURCES if f not in have] + ([] if have & set(known_bodies.TARGETS) else [''])
    if absent: raise ValueError(_not_found(absent))
    for target in (False, True):
        missing = [p for p in PLACES if not any(e['place'] == p and e['target'] == target for e in index)]
        if missing: raise ValueError(_missing(missing))


def _not_found(names):
    """names: '' stands for any female body."""
    any_of = txt('a female body ({names})', names=', '.join(known_bodies.TARGETS)); return txt('These bodies were not found: {names}. Install them in Penumbra, or add their file here.', names=', '.join(n or any_of for n in names))


def add_body(path):
    """Add a body from a .pmp file that is not installed. Returns its name."""
    m = _Mod(path); name = family_of(m.name) or family_of(Path(path).stem); r = read_body(m, name)
    if not r: raise ValueError(txt('This file is not one of the bodies Crossweave knows: {names}.', names=', '.join(k[0] for k in known_bodies.KNOWN)))
    (DATA / 'bodies').mkdir(parents=True, exist_ok=True); index = catalogue_index(); k = len(index); _write_body(DATA / 'bodies', index, name, r, Path(path).name)
    for e in index[k:]: e['added'] = True
    config.write_whole(DATA / 'bodies/index.json', lambda o: o.write(json.dumps(index, ensure_ascii=False, indent=1).encode())); return name


def _missing(places): return txt('Your bodies lack a part: {what}. Install a complete body, then prepare the bodies again from the settings.', what=', '.join(txt(dict(top='Top', dwn='Legs', glv='Gloves', sho='Shoes')[p]) for p in places))


def _activate(new):
    """Replace the bodies in use by the ones just read."""
    old = DATA / 'replaced'; now = DATA / 'bodies'
    if old.exists(): shutil.rmtree(old)
    if now.exists(): now.replace(old)
    new.replace(now); shutil.rmtree(old, ignore_errors=True)


def catalogue_index():
    try: return json.loads((DATA / 'bodies/index.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): return []
def ready(): f = {e['family'] for e in catalogue_index()}; return (DATA / 'bodies/skeletons.npz').is_file() and f.issuperset(known_bodies.SOURCES) and bool(f & set(known_bodies.TARGETS))


def name_words(t):
    """What a variant is called, whatever the spelling: “W.C - Small Butt” and “Small - Watermelon Crushers - A” are the same."""
    r = set()
    for x in re.split(r'\s+-\s+|[/,()]', t.lower()):
        l = [y for y in re.findall(r'[a-z]+', x.replace('.', '')) if y not in ('butt', 'chest', 'bust', 'size', 'body', 'hips', 'legs', 'the', 'type', 'gen', 'sfw', 'yiggle')]
        if l: r.add(''.join(y[0] for y in l) if len(l) > 1 else l[0])
    return {x for x in r if len(x) > 1}


def kinds(title):
    """Variants of one body that go together from the chest to the legs: LavaBod+ and its LaRue shape do not share the same waist, nor Yiggle the same bones."""
    return tuple(k for k in ('larue', 'yiggle') if k in title.lower().replace(' ', ''))
def twin(l, title, chest):
    """The piece of l that is title in the variant of that chest, title itself if there is none."""
    bare = lambda t: [x for x in re.split(r'\s*-\s*', t.lower()) if not kinds(x)]
    have = {k for e in l for k in kinds(e['title'])}; want = tuple(k for k in kinds(chest) if k in have)       # hands and feet have no LaRue shape
    return title if kinds(title) == want else next((e['title'] for e in l if kinds(e['title']) == want and bare(e['title']) == bare(title)), title)


def closed(p):
    """The skin with its small round holes on the chest filled: some bodies have a separate patch there, and the skin of an outfit would gather in spikes around the hole."""
    f = geo.Fabric(p['P'], p['T']); e = np.concatenate([p['T'][:, [0, 1]], p['T'][:, [1, 2]], p['T'][:, [2, 0]]]); g = np.sort(f.w[e], 1); _, back, n = np.unique(g, axis=0, return_inverse=True, return_counts=True); e = e[n[back.ravel()] == 1]
    if not len(e): return p
    l = np.arange(f.n)       # edges that follow each other form one outline
    while True:
        m = l.copy(); a, b = f.w[e].T; np.minimum.at(m, a, l[b]); np.minimum.at(m, b, l[a]); m = m[m]
        if (m == l).all(): break
        l = m
    P, T, W, UV = [p['P']], [p['T']], [p['W']], [p['UV']]; n = len(p['P'])
    for k in np.unique(l[f.w[e[:, 0]]]):
        o = e[l[f.w[e[:, 0]]] == k]; i = np.unique(o); Q = p['P'][i]; u = p['UV'][i]; c = Q.mean(0)
        if not 8 <= len(o) <= 200 or np.linalg.norm(Q - c, axis=1).max() > .035 or c[1] < 1.1 or c[2] < .03 or np.ptp(u, axis=0).max() > .12: continue
        P.append(c[None]); T.append(np.stack([o[:, 1], o[:, 0], np.full(len(o), n)], 1)); W.append(p['W'][i].mean(0)[None]); UV.append(u.mean(0)[None]); n += 1
    return p if len(P) == 1 else p | dict(P=np.concatenate(P), T=np.concatenate(T), W=np.concatenate(W), UV=np.concatenate(UV))


class Catalogue:
    """Bodies read on this computer. An entry is a dictionary: file, place, family, title..."""
    def __init__(self): self.f = [e | dict(naked=e['naked'] and not re.search(r'\bsfw\b', e['title'], re.I)) for e in catalogue_index()]; self.c = {}
    def read_data(self, e):
        if e['file'] not in self.c: p = _load(DATA / 'bodies' / (e['file'] + '.npz')); self.c[e['file']] = closed(p) if e['place'] == 'top' else p
        return self.c[e['file']]
    def raw_model(self, e): return (DATA / 'bodies' / (e['file'] + '.mdl')).read_bytes()
    def title(self, e): return f"{e['family']} · {e['title']}" if e['title'] not in ('', '-', e['family']) and e['title'].lower() not in ('core files', 'sfw') else e['family']
    def known(self): return list(dict.fromkeys(e['family'] for e in self.f))
    def families(self): return list(dict.fromkeys(e['family'] for e in self.f if e['target'] and e['place'] in ('top', 'dwn')))
    def targets(self, place, family=None):
        """Pieces one can convert to, bare ones first: a chest pressed by a bra is not a body shape."""
        l = [e for e in self.f if e['target'] and e['place'] == place and (family is None or e['family'] == family)]; bare = [e for e in l if e['naked']]; return bare or l
    def offers(self, place, family):
        """Pieces to choose from for a family: its own, otherwise those of another body that has them."""
        return next((l for f in (family, *known_bodies.TARGETS) if (l := self.targets(place, f))), [])
    def usual(self, place, family, hint='', chest=''):
        """Default piece of a family: the one named like the variant of the mod, otherwise medium, no muscles, no extra bones (Teardrop is the medium of LavaBod+). chest: title of the chest it has to join."""
        l = self.offers(place, family); w = name_words(hint)
        def score(e): n = e['title'].lower(); has = lambda t: bool(re.search(t, n)); return 3 * has('buff') + 2 * has(r'yiggle|^\(yas') + 4 * has('trans|penis|amab|erect|flaccid|puffy|stabb|baller|perky|belly|flat') + has(r'small|long|\bx?s\b') + .5 * has(r'large|\bx?l\b') - has(r'medium|\bm\b|teardrop') - 9 * bool(w and w == name_words(e['title'])) + (20 * len(set(kinds(e['title'])) ^ set(kinds(chest))) if chest else 0)
        return min(l, key=score) if l else None
    def choose(self, place, skin=None, family=None, hint=''):
        """Installed body on which the mod was made, and the mean gap in metres (0: that very body, None: nothing to compare).
        Authors press or remove the skin under tight fabric but leave the rest untouched: the share of points that did not move at all says more than the mean gap."""
        c = [e for e in self.f if e['place'] == place and not e['target']]
        if not c: raise ValueError(_missing([place]))
        default = lambda: (c[0], None)
        if skin is None: return default()
        same = [e for e in c if e['layout'] == skin['layout']]; own = np.arange(len(skin['P']))
        if same:       # a dress may carry the skin of the legs too: only what belongs to this piece is compared
            own = np.flatnonzero(Flat.of(self.read_data(same[0]))(skin['UV'], skin['P'][:, 0])[2])
            if len(own) < 60: return default()
        k = own[np.linspace(0, len(own) - 1, min(len(own), 1200)).astype(int)]; q = skin['P'][k]; w = name_words(hint)
        def score(e):
            known = e['file'] in self.c; b = self.read_data(e)
            if not known: self.c.pop(e['file'], None)       # dozens of bodies are compared: only the chosen one stays in memory
            if same:       # same textures: the very same spot of both skins is compared
                I, B, ok = Flat.of(b).find(skin['UV'][k], q[:, 0], q); ok = ok < .004; d = np.linalg.norm(np.einsum('nk,nkc->nc', B, b['P'][I]) - q, axis=1)[ok]
                return (float(np.mean(np.minimum(d, .03))), float((d < 1e-4).mean())) if ok.sum() >= min(30, len(k) / 4) else (.03, 0.)
            return float(np.mean(np.minimum(np.sqrt(geo.d2(q, b['P']).min(1)), .03))), 0.
        n = {e['file']: score(e) for e in same or c}; mine = [e for e in same if e['family'].replace(' (YAS)', '') == (family or '').replace(' (YAS)', '')]
        if mine and all(n[e['file']] == (.03, 0.) for e in mine): return default()       # only the edge of this piece shows, a wrist for example: the name of the outfit says more
        top = max(x[1] for x in n.values()); l = same or c
        if top > .3: l = [e for e in l if n[e['file']][1] > top - .025]
        named = [e for e in l if w and w == name_words(e['title'])] if top > .3 else []
        b = min(named or l, key=lambda e: n[e['file']][0] + (0 if family and e['family'] == family else 5e-5) + 2e-5 * (not e['naked']) + 2e-5 * ('yiggle' in e['title'].lower())); gap = n[b['file']][0]
        if gap > 2e-4 and not named and any(e['naked'] for e in l):       # an unknown body is learned from a whole one: the others lack the skin under their underwear
            b = min((e for e in l if e['naked']), key=lambda e: n[e['file']][0] + (0 if family and e['family'] == family else 5e-5) + 2e-5 * ('yiggle' in e['title'].lower())); gap = n[b['file']][0]
        others = [n[e['file']][1] for e in same if abs(n[e['file']][0] - gap) > 1e-4]       # the other shapes
        absent = w & {'small', 'medium', 'large', 'xs', 'xl'} and not w & name_words(b['title'])       # “Medium” in a mod while the installed body has no such size
        return b, 0. if named or top > .9 and gap < 1.5e-4 or not absent and top > max(others, default=0) + .015 and top > .3 else gap


# ---------- matching of two bodies
class Flat:
    """The skin laid flat, as in its texture: finds the triangle that holds a texture coordinate, on the right side of the body."""
    N = 160
    @staticmethod
    def of(p):
        if '_flat' not in p: p['_flat'] = Flat(p['P'], p['T'], p['UV'])
        return p['_flat']
    def __init__(self, P, T, UV):
        self.T = T; self.P = P; w = np.unique((UV % 1).round(4) * [1, 1] + np.stack([10 * np.sign(P[:, 0].round(3)), 0 * P[:, 0]], 1), axis=0, return_inverse=True)[1].ravel(); lo = np.full((w.max() + 1, 3), np.inf); hi = -lo; np.minimum.at(lo, w, P); np.maximum.at(hi, w, P); self.twice = (np.linalg.norm(hi - lo, axis=1) > .0015)[w][T].any(1)       # folds: two places drawn at the same spot
        u = np.floor(UV.min(0) + 1e-4); self.U = (UV % 1)[T]; big = np.ptp(self.U, axis=1).max(1) > .5; self.side = np.sign(np.where(np.abs(m := P[T][:, :, 0].mean(1)) < .002, 0, m)); lo = np.floor(self.U.min(1) * self.N).astype(int); hi = np.floor(self.U.max(1) * self.N).astype(int); w = np.where(big[:, None], 0, hi - lo + 1); n = w[:, 0] * w[:, 1]; t = np.repeat(np.arange(len(T)), n); k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n); c = lo[t] + np.stack([k // np.maximum(w[t, 1], 1), k % np.maximum(w[t, 1], 1)], 1); key = c[:, 0] * (self.N + 1) + c[:, 1]; o = np.argsort(key, kind='stable'); self.key, self.tri = key[o], t[o]
        a, b, c = self.U.transpose(1, 0, 2); self.a, self.e, self.f = a, b - a, c - a; d = self.e[:, 0] * self.f[:, 1] - self.e[:, 1] * self.f[:, 0]; self.d = np.where(np.abs(d) < 1e-14, np.inf, d)
    def __call__(self, UV, x): I, B, e = self.find(UV, x); return I, B, e < .004
    def find(self, UV, x, near=None, folds=False):
        """Points of the skin at these texture coordinates: vertices (n, 3), shares (n, 3), and how far off in the drawing. near: positions that settle the matter where two places share one drawing. x: sideways position, for skins whose two sides share one drawing."""
        u = UV % 1; I = np.zeros((len(u), 3), int); B = np.tile([1., 0, 0], (len(u), 1)); best = np.full(len(u), np.inf); fold = np.zeros(len(u), bool); c = np.floor(u * self.N).astype(int)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                q = np.flatnonzero(best > 1e-9) if i or j else np.arange(len(u))
                if not len(q): continue
                k = (c[q, 0] + i) * (self.N + 1) + c[q, 1] + j; s = np.searchsorted(self.key, k); n = np.searchsorted(self.key, k, 'right') - s; r = np.repeat(q, n); t = self.tri[np.repeat(s - np.cumsum(n) + n, n) + np.arange(n.sum())]; ok = self.side[t] * np.where(np.abs(x[r]) < .002, 0, np.sign(x[r])) >= 0; r, t = r[ok], t[ok]
                if not len(r): continue
                p = u[r] - self.a[t]; v = (p[:, 0] * self.f[t, 1] - p[:, 1] * self.f[t, 0]) / self.d[t]; w = (self.e[t, 0] * p[:, 1] - self.e[t, 1] * p[:, 0]) / self.d[t]; b = np.stack([1 - v - w, v, w], 1); b = b.clip(0); b /= b.sum(1, keepdims=True); e = np.linalg.norm(np.einsum('nk,nkc->nc', b, self.U[t]) - u[r], axis=1); o = np.lexsort((e if near is None else np.maximum(e, 1e-6) + 1e-3 * np.linalg.norm(np.einsum('nk,nkc->nc', b, self.P[self.T[t]]) - near[r], axis=1), r)); first = o[np.r_[True, r[o][1:] != r[o][:-1]]]; z = first[e[first] < best[r[first]]]; best[r[z]] = e[z]; I[r[z]] = self.T[t[z]]; B[r[z]] = b[z]; fold[r[z]] = self.twice[t[z]]
        return (I, B, best, fold) if folds else (I, B, best)


def shift(a, b, UV, P):
    """How far the skin moves from body a to body b at given texture coordinates, and where this is known."""
    I, A, k = Flat.of(a).find(UV, P[:, 0], P); J, B, l, fold = Flat.of(b).find(UV, P[:, 0], P, True); Q = np.einsum('nk,nkc->nc', A, a['P'][I]); d = np.einsum('nk,nkc->nc', B, b['P'][J]) - Q
    clear, fold = np.flatnonzero(~fold & (np.maximum(k, l) < 1e-4)), np.flatnonzero(fold)
    if len(clear) > 12 and len(fold):       # folds of the new body: the side that moves like the surroundings
        m = np.concatenate([np.median(d[clear[np.argpartition(geo.d2(P[q], P[clear]), 9, axis=1)[:, :9]]], axis=1) for q in np.array_split(fold, len(fold) // 400 + 1)]); J[fold], B[fold], l[fold] = Flat.of(b).find(UV[fold], P[fold, 0], Q[fold] + m); d[fold] = np.einsum('nk,nkc->nc', B[fold], b['P'][J[fold]]) - Q[fold]
    e = np.maximum(k, l); ok = (e < .004) & (np.linalg.norm(d, axis=1) < .09)
    good = np.flatnonzero(ok & (e < 1e-4)); off = np.flatnonzero(ok & (e >= 1e-4))       # just outside the drawing, at a seam or at the edge of the neck: the closest triangle may belong to another place, so such a point moves like its neighbour
    if len(good) and len(off):
        for q in np.array_split(off, len(off) // 400 + 1): D = geo.d2(P[q], P[good]); m = D.min(1); w = (D <= 1.5 * m[:, None] + 1e-10).astype(float); near = m < .03 ** 2; d[q[near]] = (w[near] @ d[good]) / w[near].sum(1, keepdims=True)       # on the middle line, both sides count
    far = np.flatnonzero(ok & (np.linalg.norm(d, axis=1) > .006)); every = np.flatnonzero(ok)       # a drawing with a stray triangle: one point that leaves its surroundings
    if len(every) > 12:
        for q in np.array_split(far, len(far) // 400 + 1):
            if len(q): n = np.argpartition(geo.d2(P[q], P[every]), 9, axis=1)[:, :9]; m = np.median(d[every[n]], axis=1); bad = np.linalg.norm(d[q] - m, axis=1) > .004 + .4 * np.linalg.norm(m, axis=1); d[q[bad]] = m[bad]
    m = ok & (np.abs(P[:, 0]) < 2e-4) & (np.abs(P[:, 0] + d[:, 0]) < .003); d[m, 0] = -P[m, 0]       # the middle line stays in the middle: a little to one side, it opens a jagged line
    return np.where(ok[:, None], d, 0), ok


def spread(p, d, ok, rounds=60):
    """Give the points without a known move that of their surroundings."""
    f = geo.Fabric(p['P'], p['T']); k = f.average(ok.astype(float)); v = f.average(d * ok[:, None]) / np.maximum(k, 1e-9)[:, None]; m = (k > 0).astype(float); have = m.copy()
    for _ in range(rounds):
        if have.all(): break
        n = f.neighbours(have); new = (have == 0) & (n > 0); v = np.where(new[:, None], f.neighbours(v * have[:, None]) / np.maximum(n, 1)[:, None], v); have = np.maximum(have, new)
    return np.where(ok[:, None], d, f.smooth_out(v, 150 if (~ok).mean() > .02 else 8, m)[f.w])


@functools.lru_cache(1)
def _rest():
    """Bones at rest: names, parents and places for the man, names and places for the woman."""
    with np.load(DATA / 'bodies/skeletons.npz') as d: nh, nl = [list(map(str, d[r + '_n'])) for r in ('c0101', 'c0201')]; return nh, list(d['c0101_p']), d['c0101_M'], nl, d['c0201_M']


def _by_bone(src, tgt):
    """Roughly place the source body on the target, bone by bone (each with its own length and thickness)."""
    nh, par, H, nl, L = _rest(); pos = lambda M: M[:, :3, 3]
    act = ['j_kosi', 'j_sebo_a', 'j_sebo_b', 'j_sebo_c', 'j_kubi', 'j_kao', 'j_mune_l', 'j_mune_r'] + [b + c for c in ('_l', '_r') for b in ('j_sako', 'j_ude_a', 'j_ude_b', 'j_te', 'j_asi_a', 'j_asi_b', 'j_asi_c', 'j_asi_d', 'j_asi_e') + tuple(f'j_{d}_{k}' for d in ('oya', 'hito', 'naka', 'kusu', 'ko') for k in 'ab')]
    act = [a for a in act if a in nh and a in nl]; child_of = {'j_sebo_a': 'j_sebo_b', 'j_sebo_b': 'j_sebo_c', 'j_sebo_c': 'j_kubi', 'j_kubi': 'j_kao'}
    for c in ('_l', '_r'):
        ch = ['j_sako', 'j_ude_a', 'j_ude_b', 'j_te', 'j_naka_a', 'j_naka_b']; ch2 = ['j_asi_a', 'j_asi_b', 'j_asi_c', 'j_asi_d', 'j_asi_e']
        for l in (ch, ch2): child_of |= {a + c: b + c for a, b in zip(l, l[1:])}
        for f in ('oya', 'hito', 'naka', 'kusu', 'ko'): child_of[f'j_{f}_a{c}'] = f'j_{f}_b{c}'
    def ancestor(o):
        if o in act: return o
        m = re.match(r'iv_(oya|hito|naka|kusu|ko)_c(_[lr])', o)
        if m: return f'j_{m[1]}_b{m[2]}'
        if o.startswith('iv_asi_'): return 'j_asi_e' + o[-2:]
        if o in nh:
            i = nh.index(o)
            while i >= 0:
                if nh[i] in act: return nh[i]
                i = par[i]
        if 'mune' in o: return 'j_mune' + o[-2:]
        if 'nitoukin' in o: return 'j_ude_a' + o[-2:]
        if 'daitai' in o: return 'j_asi_a' + o[-2:]
        return 'j_kosi'
    def bone_weights(p):
        w = np.zeros((len(p['P']), len(act)))
        for k, o in enumerate(p['bone_names']): w[:, act.index(ancestor(o))] += p['W'][:, k]
        return w / np.maximum(w.sum(1, keepdims=True), 1e-9)
    ws, wc = bone_weights(src), bone_weights(tgt); X = np.zeros_like(src['P']); thickness = {}
    def rep(M, part_names, o):
        a = pos(M)[part_names.index(o)]; e = child_of.get(o); d = pos(M)[part_names.index(e)] - a if e in part_names else M[part_names.index(o)][:3, 0] * .03
        x = geo.unit(d); up = M[part_names.index(o)][:3, 2]; z = geo.unit(up - x * (up @ x)); return a, np.stack([x, np.cross(z, x), z], 1), np.linalg.norm(d)
    for k, o in enumerate(act):
        ah, Rh, lh = rep(H, nh, o); al, Rl, ll = rep(L, nl, o)
        def r(p, w, a, R):
            m = w[:, k] > .5
            if m.sum() < 8: return None
            q = (p['P'][m] - a) @ R; q = q[np.unique(np.round(q / .012).astype(int), axis=0, return_index=True)[1]]; return np.percentile(np.hypot(*(q[:, 1:] - np.median(q[:, 1:], 0)).T), 80)
        if o == 'j_kosi':        # the pelvis has no useful bone length: compare the skin itself
            Rh = Rl = np.eye(3)[[1, 2, 0]].T; h = [np.ptp(p['P'][w[:, k] > .5][:, 1]) for p, w in ((src, ws), (tgt, wc))]
        a, b = r(src, ws, ah, Rh), r(tgt, wc, al, Rl); thick = b / a if a and b else thickness.get('last_folder', .6); thickness['last_folder'] = thick = float(np.clip(thick, .3, 1.3))
        lengths = h[1] / h[0] if o == 'j_kosi' else ll / lh if o in child_of else thick
        X += ws[:, k:k + 1] * (((src['P'] - ah) @ Rh * [lengths, thick, thick]) @ Rl.T + al)
    return X


def _sample(P, G, step):
    """One point per small cell and per region."""
    k = np.concatenate([np.floor(P / step), G.argmax(1)[:, None]], 1).astype(np.int64); return np.sort(np.unique(k, axis=0, return_index=True)[1])


def fit_bodies(src, tgt, say, initial, shape=None):
    """Anchor points (source, target): placed by bone, then gradually refitted to the target skin. shape: real positions of the target, when tgt is a simplified one."""
    Gs, Gc = regions(src['W'], src['bone_names']), regions(tgt['W'], tgt['bone_names']); X0 = initial; w = geo.weld_vertices(src['P']); N0 = geo.normals_of(src['P'], src['T'], w)
    fine = Gs[:, 5:].max(1) > .5; i1 = _sample(src['P'], Gs, .021); i2 = _sample(src['P'], Gs, .009); chest = (Gs[:, 0] > .5) & (_on_chest(src['P']) > 0); i3 = _sample(src['P'], Gs, .009); i = np.unique(np.concatenate([i1[~fine[i1]], i2[fine[i2]], i3[chest[i3]]]))       # closer together where the breasts will stretch them apart
    Y, X, G = src['P'][i], X0[i], Gs[i]; S = geo.Surface(tgt['P'], tgt['T'], Gc, .035)
    A = ((G @ G.T) ** 2).astype('f4'); D = geo.d2(Y, Y); sf = np.where(G[:, 5:].max(1) > .5, .35, 1.); SF = np.minimum(sf[:, None], sf[None]).astype('f4')
    # rotation of the normals approximated from the deformation of the triangles
    N1 = geo.normals_of(X0, src['T'], w)[i]
    for sig in (.12, .12, .08, .08, .055, .055, .04, .04, .03, .022, .022, .018):
        ok = lambda a, b: ((G[a] * S.G[b]).sum(1) > .35) & ((N1[a] * S.N[b]).sum(1) > .2)
        e, d, j = S.signed_distance(X, ok); v = j >= 0; jj = np.maximum(j, 0); dep = np.where(v[:, None], S.P[jj] - X, 0)
        dep = np.where((np.linalg.norm(dep, axis=1) < .03)[:, None], dep, 0)
        dv = np.concatenate([dep, np.ones((len(X), 1))], 1).astype('f4') * v[:, None]
        r = geo.par(lambda sl: (np.exp(D[sl] * (-.5 / (sig * SF[sl]) ** 2)) * A[sl]) @ dv, len(X), 400); X = X + r[:, :3] / np.maximum(r[:, 3:], 1e-6)
    ok = lambda a, b: ((G[a] * S.G[b]).sum(1) > .35) & ((N1[a] * S.N[b]).sum(1) > 0)
    e, d, j = S.signed_distance(X, ok); v = (j >= 0) & (d < .012); X[v] = S.P[j[v]]; N1 = N1.copy(); N1[v] = S.N[j[v]]
    if shape is not None: X[v] = np.einsum('nk,nkc->nc', S.B[j[v]], shape[S.I[j[v]]]); M = geo.normals_of(shape, tgt['T'], geo.weld_vertices(shape)); N1[v] = geo.unit(np.einsum('nk,nkc->nc', S.B[j[v]], M[S.I[j[v]]]))
    say(txt('The two bodies are matched'))
    return dict(Y=Y[v], X=X[v], G=G[v], N=N0[i][v], NX=N1[v])



def same_piece(a, b): return a is b or a['P'].shape == b['P'].shape and np.array_equal(a['P'], b['P'])


def relief(p, rounds=30):
    """What the muscles add to the front of the torso (pectorals, abdominals): the skin minus the same skin ironed. Tight fabric has it too, and it would leave a fold across the breasts."""
    f = geo.Fabric(p['P'], p['T']); P = f.average(p['P']); G = f.average(regions(p['W'], p['bone_names'])); ramp = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1); w = ramp(P[:, 1], 1.08, 1.14) * ramp(P[:, 1], 1.46, 1.40) * ramp(P[:, 2], .0, .04) * np.clip(2 * G[:, 0] - .6, 0, 1)
    flat = f.smooth_out(P, rounds, 1 - w); d = P - flat; size = np.linalg.norm(d, axis=1, keepdims=True); return (d * np.minimum(1, .015 / np.maximum(size, 1e-9)))[f.w]


def without_breasts(p, around=.022, rounds=10):
    """The same skin with a flat chest: the zone carried by the breast bones is stretched like a membrane over its rim. Every point keeps its number, so the way back is exact.
    rounds: the membrane is relaxed until each piece of breast takes its fair share of the flat chest, otherwise the tip would be crushed into a dot."""
    k = [i for i, n in enumerate(p['bone_names']) if 'mune' in n]
    if not k: return p['P']
    f = geo.Fabric(p['P'], p['T']); P = f.average(p['P']); core = f.average(p['W'][:, k].sum(1)) > .02; _, d = geo.Grid(P[core], around).closest(P); zone = d < around       # beyond the weights, down to the ribs
    top = P[core][:, 1].max() - .02; zone &= P[:, 1] < top
    T = f.w[p['T']]; T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]; T = T[zone[T].any(1)]; e = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); i, j = e.T; n = len(P); z = zone[:, None]; a, b = np.r_[i, j], np.r_[j, i]; long = np.maximum(np.linalg.norm(P[i] - P[j], axis=1), 1e-6); w = 1 / long; X = P.copy()
    for _ in range(rounds):
        c = np.r_[w, w]; D0 = np.maximum(np.bincount(a, c, n), 1e-9)[:, None]; pull = lambda V: np.stack([np.bincount(a, c * V[b, q], n) for q in range(3)], 1)
        R = np.where(z, pull(X) - D0 * X, 0); D = R / D0; r = (R * R / D0).sum(0); stop = 1e-10 * max(r.max(), 1e-12)
        for _ in range(400):       # conjugate gradient
            Q = np.where(z, D0 * D - pull(D), 0); h = r / np.maximum((D * Q).sum(0), 1e-30); X += h * D; R -= h * Q; new = (R * R / D0).sum(0)
            if new.max() < stop: break
            D = R / D0 + new / np.maximum(r, 1e-30) * D; r = new
        stretch = np.linalg.norm(X[i] - X[j], axis=1) / long; stretch = np.clip(stretch / np.median(stretch), .3, 3.); near = np.bincount(a, np.r_[stretch, stretch], n) / np.maximum(np.bincount(a, minlength=n), 1); w = w * (.5 * (near[i] + near[j])) ** 1.2       # an edge drawn too short is loosened, one drawn too long is tightened
    return p['P'] + (X - P)[f.w]


def landmarks(src, tgt, say=lambda s: None, flat=None, arch=None):
    """Matching points of two bodies, given piece by piece (top, dwn, glv, sho), kept on disk.
    A flat chest does not know where to go on a breast: it is matched with the new body without its breasts, then every point is given its place on them.
    flat: the source before its feet were arched; arch: the pose of the feet of the new body."""
    h = hashlib.md5(b'c6'); [h.update(p[k].tobytes()) for p in (*src, *tgt) for k in ('P', 'T')]; f = DATA / 'fits' / (h.hexdigest()[:16] + '.npz')
    if not f.exists():
        f.parent.mkdir(exist_ok=True); A, B = merge(src), merge([tgt[0] | dict(P=without_breasts(tgt[0])), *tgt[1:]]); X = _by_bone(merge(flat or src), B)       # the two skins are not drawn alike: only the bones and the shape tell where a point goes
        if arch: n = len(src[3]['P']); X[-n:] = arch(X[-n:])
        r = fit_bodies(A | dict(P=A['P'] - np.concatenate([relief(src[0]), *(np.zeros_like(p['P']) for p in src[1:])])), B, say, X, np.concatenate([p['P'] for p in tgt])); config.write_whole(f, lambda o: np.savez(o, **r))
    with np.load(f) as z: return dict(z)


def _on_chest(P):
    """1 on the front of the male chest, 0 elsewhere, with a soft edge."""
    ramp = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1); return ramp(P[:, 1], 1.12, 1.17) * ramp(P[:, 1], 1.47, 1.42) * ramp(P[:, 2], .0, .04)


class Field:
    """Continuous deformation of space, derived from the landmarks by moving least squares.
    Near the skin it follows the skin; further away it becomes smoother and smoother."""
    def __init__(self, r): self.__dict__.update({k: r[k] for k in ('Y', 'X', 'G', 'N', 'NX')})

    def distance(self, Q, G):
        """Distance from each point to the landmarks of its body region."""
        A = self.G.astype('f4').T; return geo.par(lambda sl: np.sqrt((geo.d2(Q[sl], self.Y) + np.where(np.asarray(G[sl], 'f4') @ A > .3, 0, .09)).min(1)), len(Q), 1200)

    def __call__(self, Q, G, looseness=1., want_jacobian=False, dist=None):
        Q = np.asarray(Q, float); c = self.Y.mean(0); Y = (self.Y - c).astype('f4'); X = (self.X - self.X.mean(0)).astype('f4'); G = np.asarray(G, 'f4'); Ga = self.G.astype('f4')
        fine = G[:, 5:].max(1) > .5; smin = np.where(fine, .008, .022 - .012 * _on_chest(Q) * np.clip(2 * G[:, 0] - .6, 0, 1))       # breasts come out of a flat chest: a wide average would shrink them
        mono = np.concatenate([np.ones((len(Y), 1)), Y, X, np.einsum('ni,nj->nij', Y, Y).reshape(-1, 9), np.einsum('ni,nj->nij', X, Y).reshape(-1, 9)], 1).astype('f4')
        def f(sl):
            q = (Q[sl] - c).astype('f4'); D = geo.d2(q, Y); A = (G[sl] @ Ga.T).clip(0) ** 2 + 1e-4
            De = np.where(A > .1, D, D + .09); m = np.sqrt(De.min(1)) if dist is None else dist[sl]; u = np.clip((m - .008) / .035, 0, 1); sg = np.sqrt(smin[sl] ** 2 + (m * (.75 + 2.4 * looseness * u)) ** 2)[:, None]
            E = -De / (2 * sg ** 2); K = np.exp(E - E.max(1, keepdims=True)) * A
            M = (K @ mono).astype(float); w = M[:, 0]; my, mx = M[:, 1:4] / w[:, None], M[:, 4:7] / w[:, None]
            C = M[:, 7:16].reshape(-1, 3, 3) / w[:, None, None] - np.einsum('ni,nj->nij', my, my); B = M[:, 16:].reshape(-1, 3, 3) / w[:, None, None] - np.einsum('ni,nj->nij', mx, my)
            t = np.maximum(np.trace(C, axis1=1, axis2=2), 1e-9); k = np.clip(np.trace(B, axis1=1, axis2=2) / t, .35, 1.)
            lam = (.06 * t + 1e-7)[:, None, None]; J = np.linalg.solve(np.transpose(C + lam * np.eye(3), (0, 2, 1)), np.transpose(B + lam * k[:, None, None] * np.eye(3), (0, 2, 1))).transpose(0, 2, 1)
            return mx + np.einsum('nij,nj->ni', J, q - my) + self.X.mean(0), J
        x, J = geo.par(f, len(Q), 400); return (x, J) if want_jacobian else x


# ---------- arched foot (heels): the pose comes from the skin of the mod, matched by its texture coordinates
def _toe(p): return sum((p['W'][:, k] for k, o in enumerate(p['bone_names']) if o.startswith(('j_asi_e', 'iv_asi'))), np.zeros(len(p['P'])))


def foot_pose(model, skin):
    """Rotations of the mod's foot and toes relative to the resting foot, or None if the foot is flat."""
    i = np.linspace(0, len(skin['P']) - 1, min(len(skin['P']), 2500)).astype(int); q = np.c_[skin['UV'][i] % 1, (skin['P'][i, 0] > 0) * 9.]; c = np.c_[model['UV'] % 1, (model['P'][:, 0] > 0) * 9.]; d = geo.d2(q, c); j = d.argmin(1); ok = d[np.arange(len(i)), j] < 1e-5
    A, B = model['P'][j[ok]], skin['P'][i[ok]]
    if ok.sum() < 150 or np.median(np.linalg.norm(A - B, axis=1)) < .006: return None
    b = _toe(model)[j[ok]]; r = {}
    for c in (0, 1):
        for k, m in (('foot', b < .3), ('toe', b > .7)):
            m = m & ((A[:, 0] > 0) == bool(c)) & (A[:, 1] < .16)
            if m.sum() < 25: return None
            a0, b0 = A[m].mean(0), B[m].mean(0); U, _, V = np.linalg.svd((A[m] - a0).T @ (B[m] - b0)); D = np.diag([1, 1, np.sign(np.linalg.det(U @ V))]); R = (U @ D @ V).T; r[k, c] = (R, b0 - R @ a0)
    return r


def pose_for_target(pose):
    """The same rotations around the ankles and toes of the new body, which are elsewhere."""
    nh, _, H, nl, L = _rest(); r = {}
    for (what, c), (R, d) in pose.items():
        b = ('j_asi_d' if what == 'foot' else 'j_asi_e') + ('_l' if L[nl.index('j_asi_d_l')][0, 3] * (c - .5) > 0 else '_r'); v = L[nl.index(b)][:3, 3] - H[nh.index(b)][:3, 3]; r[what, c] = (R, d + v - R @ v)
    return r


def pose_foot(p, pose, Q):
    """Apply the pose to points close to foot p."""
    b = _toe(p); k = _nearest(p['P'], Q); w = np.clip(b[k], 0, 1)[:, None]; r = np.zeros_like(Q); g = (Q[:, 0] > 0).astype(int)
    for c in (0, 1):
        m = g == c
        def t(what): R, d = pose[what, c]; return Q[m] @ R.T + d
        a, e = t('foot'), t('toe'); r[m] = a * (1 - w[m]) + e * w[m]
    return r


def _nearest(P, Q): return geo.par(lambda s: geo.d2(Q[s], P).argmin(1), len(Q), 800)
