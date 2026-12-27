"""Project: conversion, automatic corrections, history, saving and export."""
import functools, hashlib, json, os, re, sys, time, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import numpy as np
from . import config, checks, bodies, geo, mdl, opacity, outfit, tools, trims, toggles
from .pack import Pack
from .outfit import SKIN, Outfit
from .language import txt


@functools.lru_cache(1)
def code_digest():
    """Identifies the calculations themselves, not the version shown: works from the sources and in the built packages."""
    def read(c): return [c.co_code.hex(), c.co_names, [read(k) if hasattr(k, 'co_code') else sorted(map(repr, k)) if isinstance(k, frozenset) else repr(k) for k in c.co_consts]]
    try: return hashlib.md5(json.dumps([read(m.__spec__.loader.get_code(m.__name__)) for m in (bodies, checks, geo, mdl, outfit, toggles, tools, trims, sys.modules[__name__])]).encode()).hexdigest()
    except (AttributeError, ImportError, TypeError): return ''       # the version number remains


class Project:
    def __init__(self, pack_path, choice=None, goal=None, say=lambda x: None, member=None):
        self.pack_path = str(Path(pack_path).absolute()); self.pack = Pack(pack_path, member); goal = goal or default_goal(); self.goal = goal; self.shape_list = tuple(goal['top']); self.choice = dict(choice) if choice is not None else {p: self.pack.suggest(p) for p in self.pack.options}; self.say = say
        if not self.choice: raise ValueError(txt('Keep at least one part of the outfit.'))
        self.T = Outfit(self.pack, self.choice, goal, say); self.base = {}; self.edits = []; self.pos = 0; self.cache = {}; self.auto = []; self.file_path = None; self.exam, self.looks = {}, {}; self.setting = [1., 1.]; self.part_names = {p.id: p.title for p in self.T.part_list}; self.exports = []; self.prints = {p: self.pack.fingerprint(p, i) for p, i in self.choice.items()}

    # ----- results kept on disk: opening an outfit again, or converting it again with the same choices, does not compute anything
    KEEP = 12

    def _result_file(self, auto_fix):
        """The name holds everything the result depends on: program, mod, choices, bodies, shapes and setting. The language only matters for the sentences about the corrections."""
        path = Path(self.pack_path); files = [path] if path.is_file() else sorted(path.rglob('*.json')); mod = [(f.name, f.stat().st_size, f.stat().st_mtime_ns) for f in files]
        used = [e['hash'] for e in (*self.T.bodies.values(), *self.goal['top'].values(), *(self.goal[p] for p in ('dwn', 'glv', 'sho')))]
        key = [config.VERSION, code_digest(), mod, self.pack.internal, sorted(self.choice.items()), sorted(self.prints.items()), used, self.shape_list, self.setting, auto_fix and txt('Trying another fabric setting')]
        return config.DATA / 'results' / (hashlib.md5(json.dumps(key, default=str).encode()).hexdigest() + ('.json' if auto_fix else '.npz'))

    def _load_result(self, auto_fix):
        before = self.setting
        try:
            g = self._result_file(True) if auto_fix else None; d = json.loads(g.read_text(encoding='utf-8')) if auto_fix else dict(edits=[], setting=self.setting, auto=[]); edits, auto, self.setting = list(d['edits']), list(d['auto']), list(d['setting']); f = self._result_file(False)
            with open(f, 'rb') as h, np.load(h) as z: base = {s: {p.id: z[f'{s} {p.id}'] for p in self.T.part_list} for s in self.shape_list}; J = {s: z[f'{s} J'] for s in self.shape_list}; seen = {p.id: z[f'seen {p.id}'] for p in self.T.part_list if f'seen {p.id}' in z}
            if any(base[s][p.id].shape != p.Y.shape for s in base for p in self.T.part_list) or any(len(j) != len(self.T.Y) for j in J.values()): raise ValueError
        except (OSError, ValueError, KeyError, TypeError, EOFError, BadZipFile, zlib.error): self.setting = before; return False
        self.base = base; self.T.J.update(J); self.T.__dict__.setdefault('seen', {}).update(seen); self.edits = edits; self.pos = len(edits); self.auto = auto; self.cache = {}; self.exam, self.looks = {}, {}
        for x in (f, g):
            try: x and os.utime(x)
            except OSError: pass
        return True

    def _save_result(self, start):
        """Positions before the corrections, which opening a saved outfit needs too; and, beside, what the automatic corrections found. start: setting before the conversion (None: no automatic correction)."""
        try:
            f = self._result_file(False); f.parent.mkdir(parents=True, exist_ok=True); arrays = {f'{s} J': self.T.J[s] if s in self.T.J else self.T.J[self.shape_list[0]] for s in self.shape_list} | {f'{s} {i}': x for s, l in self.base.items() for i, x in l.items()} | {f'seen {i}': x for i, x in self.T.__dict__.get('seen', {}).items()}; config.write_whole(f, lambda o: np.savez(o, **arrays))
            if start is not None:
                d = json.dumps(dict(edits=self.edits, setting=self.setting, auto=self.auto, positions=f.name)).encode(); end, self.setting = self.setting, start
                try: g = self._result_file(True)
                finally: self.setting = end
                config.write_whole(g, lambda o: o.write(d))
            for old in sorted(f.parent.glob('*.npz'), key=lambda p: -p.stat().st_mtime)[self.KEEP:]: old.unlink()
            for g in f.parent.glob('*.json'):       # a description goes with its positions
                if not (f.parent / str(json.loads(g.read_text(encoding='utf-8')).get('positions'))).is_file(): g.unlink()
        except (OSError, TypeError, ValueError, KeyError, AttributeError): pass       # only a shortcut: the outfit is ready without it

    # ----- conversion
    def _reshape(self, shape_name, first):
        a, m = self.setting; fixes = None if shape_name == first else {i: x for i, x in self.base[first].items() if not self.T.follows_chest(i)}
        return self.T.adjust(shape_name, a, m, fixes) if shape_name == first or self.T.per_shape else {k: v.copy() for k, v in self.base[first].items()}

    def convert_all(self, auto_fix=True, progress=lambda share: None):
        if self._load_result(auto_fix): return self
        start = list(self.setting) if auto_fix else None
        f0 = self.shape_list[0]; self.say(txt('Fitting to the {shape_name} body', shape_name=f0)); self.base = {f0: self._reshape(f0, f0)}; self.edits = []; self.pos = 0; self.cache = {}; self.exam, self.looks = {}, {}; self.auto = []
        for f in self.shape_list[1:]: self.say(txt('Fitting to the {shape_name} body', shape_name=f)); self.T.field(f); self.T.target(f)
        progress(.3); self._other_shapes(); progress(.5)
        if auto_fix: self._choose_setting(); progress(.7); self._fix()
        self._save_result(start); return self

    def _other_shapes(self):
        f0, *l = self.shape_list
        with ThreadPoolExecutor(2) as run: self.base.update(zip(l, run.map(lambda f: self._reshape(f, f0), l)))

    def _choose_setting(self):
        """Try other softness settings if the fabric folds on a shape; keep one only if it is clearly better, and worse on none of them."""
        f0 = self.shape_list[0]; shapes = self.shape_list if self.T.per_shape else (f0,); deadline = time.time() + 30; look = lambda f: checks.analyse(self.T, f, self.base[f]); folds = lambda r: any(x.problem_kind == 'fold' for x in r[0]); now = {f: look(f) for f in shapes}
        if not any(map(folds, now.values())): return
        for r in ([1.8, 1.], [.4, 1.]):
            if time.time() > deadline: break
            self.say(txt('Trying another fabric setting')); before = self.setting, self.base, dict(self.T.J); self.setting = r; self.base = {f0: self._reshape(f0, f0)}; new = {f0: look(f0)}
            if new[f0][1] < (.85 * now[f0][1] if folds(now[f0]) else now[f0][1] + .15):       # the first shape alone rules out most settings
                self._other_shapes(); new.update({f: look(f) for f in shapes[1:]})
                if all(new[f][1] < now[f][1] + .15 for f in shapes) and sum(v for _, v in new.values()) < .85 * sum(v for _, v in now.values()): now = new; self.auto = [txt('I picked the softness setting that gives the smoothest fabric.')]; continue
            self.setting, self.base, J = before; self.T.J.clear(); self.T.J.update(J)

    def _fix(self):
        """Targeted edits for the problems of every shape. An edit stays only if it helps without damaging any shape."""
        self.say(txt('Checking every chest shape')); deadline = time.time() + 45; kinds = lambda r: {(x.problem_kind, x.component, x.other) for x in r[0]}; now = {f: self.check(f) for f in self.shape_list}; todo = {}       # beyond that, users fix what they see themselves
        for f, (d, _) in now.items():
            for x in d:
                k = (x.problem_kind, x.component, x.other)
                if k not in todo or x.amount > todo[k][1].amount: todo[k] = (f, x)
        words = dict(skin='Skin was showing through', layer='Two garments were clipping', crumpled='The fabric was crumpled', fold='The fabric had a fold', ground='The hem went below the feet')
        for f, x in sorted(todo.values(), key=lambda t: (-t[1].sure, -t[1].amount))[:10]:
            for op in self._repairs(x):
                if time.time() > deadline: return
                self.T.tick(); self.add_edit(dict(op, auto=True)); after = {f: self.check(f)}       # worst shape first: most useless edits stop here
                if after[f][1] < now[f][1] - .15:
                    for g in self.shape_list: after[g] = self.check(g)
                    if all(after[g][1] < now[g][1] + .15 and kinds(after[g]) <= kinds(now[g]) for g in after) and sum(after[g][1] - now[g][1] for g in after) < 0:
                        now = after; t = txt('{problem} ({component}). This has been fixed or reduced.', problem=txt(words[x.problem_kind]), component=self.part_names[x.component]); self.auto += [t] * (t not in self.auto); break
                self.undo(); self.edits.pop(); self._forget()

    def _repairs(self, x):
        """Edits to try for a problem, in order: whole part, then only around the spot."""
        near = dict(centre=[x.component, x.vertex], reach=max(x.reach, .05)); ids = [x.component]
        if x.problem_kind == 'skin': return [dict(tool='push_off', ids=ids, amount=1.2), dict(tool='push_off', ids=ids, amount=1.5, **near)]
        if x.problem_kind == 'layer':
            m = self.T; i = np.flatnonzero(x.mark > .5) + m.tr[x.component].start; e = m.co['ext'][np.isin(m.co['i'], i)].mean() > .5; a, b = (x.component, x.other) if e else (x.other, x.component); return [dict(tool='on_top', ids=[a], other=b, amount=1.)]
        if x.problem_kind in ('crumpled', 'fold'): return [dict(tool='smooth_out', ids=ids, amount=20), dict(tool='smooth_out', ids=ids, amount=20, **near)]
        if x.problem_kind in ('check', 'trim'): return []
        return [dict(tool='lengthen', ids=ids, amount=-6)]

    # ----- history
    def state(self, shape_name=None, pos=None):
        """Positions after the first edits. Legs, gloves and shoes exist only once in the pack: every shape shows those of the first one."""
        f = shape_name or self.shape_list[0]; f0 = self.shape_list[0]; n = self.pos if pos is None else pos
        if (f, n) in self.cache: return self.cache[f, n]
        k = max((j for g, j in self.cache if g == f and j < n), default=0); X = self.cache.get((f, k), self.base[f])
        for j in range(k, n + 1):
            if j > k: X = tools.apply_edit(self.T, f, X, self.edits[j - 1])
            if f != f0: S = self.state(f0, j); X = {i: x if self.T.follows_chest(i) else S[i] for i, x in X.items()}
            self.cache[f, j] = X
            for q in [q for q in self.cache if q[0] == f and q[1] < j - 12]: del self.cache[q]
        return X
    def _forget(self):
        """Drop results that belong to edits that no longer exist."""
        for c in (self.cache, self.exam, self.looks):
            for k in [k for k in c if k[1] > self.pos]: del c[k]
    def add_edit(self, *ops):
        self._forget(); self.edits = self.edits[:self.pos] + [dict(o) for o in ops]; self.pos = len(self.edits)
    def undo(self):
        if self.pos: self.pos -= 1; return True
    def redo(self):
        if self.pos < len(self.edits): self.pos += 1; return True
    def check(self, shape_name=None):
        f = shape_name or self.shape_list[0]; k = (f, self.pos)
        if k not in self.exam:
            self.exam[k] = checks.analyse(self.T, f, self.state(f))
            for q in [q for q in self.exam if abs(q[1] - self.pos) > 12]: del self.exam[q]
        return self.exam[k]
    def look(self, shape_name=None, shown=None):
        """Problems with what the options of the mod show now (toggles.shown), for the user. The corrections go by check: the pack keeps every piece."""
        f = shape_name or self.shape_list[0]
        k = (f, self.pos, shown and shown.key)
        if k not in self.looks:
            X = self.state(f); self.looks[k] = checks.only_visible(self.T, X, checks.analyse(self.T, f, X, shown=shown)[0] if shown else self.check(f)[0], shown)
            for q in list(self.looks)[:-24]: del self.looks[q]
        return self.looks[k]
    def known(self, shape_name, shown=None):
        """Problems of a shape if they were already computed for the current state and options, otherwise None."""
        return self.looks.get((shape_name, self.pos, shown and shown.key))

    # ----- saving: the pack path and the list of edits are enough to redo everything
    def save_project(self, file_path=None):
        config.PROJECTS.mkdir(parents=True, exist_ok=True)
        if file_path or not self.file_path:
            b = re.sub(r'[^\w +-]+', ' ', self.pack.title).strip()[:60] or 'outfit'; f = Path(file_path) if file_path else config.PROJECTS / f'{b}.json'; n = 2
            while not file_path and f.exists(): f = config.PROJECTS / f'{b} {n}.json'; n += 1
            self.file_path = f
        d = dict(version=config.VERSION, title=self.pack.title, source=self.pack_path, member=self.pack.internal, prints=self.prints, choice=self.choice, variants={p: self.pack.options[p][i]['title'] for p, i in self.choice.items()}, goal=goal_names(self.goal), setting=self.setting, edits=self.edits[:self.pos], redo=self.edits[self.pos:], auto=self.auto, part_names={p.id: self.part_names[p.id] for p in self.T.part_list if self.part_names[p.id] != p.title}, exports=self.exports, date=time.strftime('%Y-%m-%d %H:%M'))
        config.write_whole(self.file_path, lambda o: o.write(json.dumps(d, ensure_ascii=False).encode())); return self.file_path

    @classmethod
    def open_project(c, file_path, say=lambda x: None):
        d = json.loads(Path(file_path).read_text(encoding='utf-8'))
        if not Path(d['source']).exists(): raise FileNotFoundError(txt('The original pack was moved or deleted: {file_path}', file_path=d['source']))
        s = c(d['source'], _same_variants(d), goal_from(d['goal']), say, d.get('member')); s.setting = d['setting']; s.convert_all(False); s.edits = d['edits'] + d.get('redo', []); s.pos = len(d['edits']); s.auto = d['auto']; s.exports = d.get('exports', []); s.file_path = Path(file_path)
        s.part_names.update({k: v for k, v in d['part_names'].items() if k in s.part_names}); return s

    def body_name(self):
        """The new body in a few words, for names and descriptions."""
        f = next(iter(self.goal['top'].values()))['family']
        return f if len(self.goal['top']) > 1 else f + ' ' + next(iter(self.goal['top']))

    # ----- export
    def export_pack(self, dest):
        M = {}
        for pl in self.choice:
            fs = self.shape_list if pl in self.T.per_shape else self.shape_list[:1]; M[pl] = {f: model(self, pl, f) for f in fs}
        n = [tools.describe(o, self.part_names) for o in self.edits[:self.pos]]; r = self.pack.write_data(dest, self.choice, M, config.VERSION, self.body_name(), txt('Base: {base}', base=self.T.base_name) + '\n' + txt('Variants: {items_list}', items_list=', '.join(self.pack.options[p][i]['title'] for p, i in self.choice.items())) + ('\n' + txt('Adjustments: {items_list}', items_list='; '.join(n)) if n else ''))
        self.exports.append(str(Path(r).absolute())); return r


def goal_for(family, chests=None, dwn=None, glv=None, sho=None, cat=None):
    """Target body: a family, then its pieces by title. chests: list of titles (the usual one if absent)."""
    cat = cat or bodies.Catalogue()
    if family not in cat.families(): raise ValueError(txt('This body is not installed: {name}', name=family))
    def find(place, title):
        if not title: return cat.usual(place, family, chest=(chests or [''])[0] if place != 'top' else '')
        l = cat.offers(place, family); e = next((e for e in l if e['title'].lower() == title.lower()), None)
        if e is None: raise ValueError(txt('“{name}” does not exist. Choices: {items_list}', name=title, items_list=', '.join(e['title'] for e in l)))
        return e
    return dict(top={e['title']: e for e in (find('top', t) for t in chests or [None])}, dwn=find('dwn', dwn), glv=find('glv', glv), sho=find('sho', sho))
def default_goal():
    c = bodies.Catalogue(); return goal_for(c.families()[0], cat=c)
def goal_names(goal): short = lambda e: [e['hash'], e['family'], e['title']]; return dict(top={k: short(e) for k, e in goal['top'].items()}, **{p: short(goal[p]) for p in ('dwn', 'glv', 'sho')})
def goal_from(d):
    """The same target as in a saved outfit, even if the bodies were read again since."""
    c = bodies.Catalogue()
    def find(place, k):
        l = c.targets(place); e = next((e for e in c.f if e['place'] == place and e['hash'] == k[0]), None) or next((e for e in l if [e['family'], e['title']] == k[1:]), None)
        if e is None: raise ValueError(txt('This body is not installed: {name}', name=f'{k[1]} {k[2]}'))
        return e
    return dict(top={n: find('top', k) for n, k in d['top'].items()}, **{p: find(p, d[p]) for p in ('dwn', 'glv', 'sho')})


def created_packs(d):
    """Packs created from a saved outfit that still exist. Only files written by Crossweave, never the original mod."""
    r = []
    for f in dict.fromkeys(d.get('exports') or []):
        try:
            if Path(f).resolve() == Path(d['source']).resolve(): continue
            with ZipFile(f) as z:
                if any(n.startswith(('crossweave/',)) for n in z.namelist()): r.append(Path(f))
        except (OSError, BadZipFile): pass
    return r
def forget(file_path):
    """Take an outfit off the list. Its corrections are kept aside, in a folder that is not listed."""
    f = Path(file_path); d = f.parent / 'removed'; d.mkdir(exist_ok=True); t = d / f.name; n = 2
    while t.exists(): t = d / f'{f.stem} {n}.json'; n += 1
    f.rename(t); return t
def forget_packs(file_path, gone):
    f = Path(file_path); d = json.loads(f.read_text(encoding='utf-8')); gone = {str(g) for g in gone}; d['exports'] = [e for e in d.get('exports') or [] if e not in gone]; m = f.stat(); t = f.with_suffix('.tmp'); t.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); os.utime(t, (m.st_atime, m.st_mtime)); t.replace(f)       # same date: the list keeps its order


def best_top(pack, choice, goal, say=lambda x: None):
    """Convert the outfit from several bodies and sizes of the same top, corrections included: a quick conversion does not predict
    the best one reliably. Returns (the best project, [(score, variant), ...] best first)."""
    c = pack.same_top(choice['top']); r = []; best = error = None
    for n, i in enumerate(c):
        head = txt('Body {n} of {total}: {name}', n=n + 1, total=len(c), name=pack.options['top'][i]['title'])
        def tell(t): say(f'{head}\n{t}')
        tell.tick = getattr(say, 'tick', lambda: None); say(head)
        ch = dict(choice, top=i) | {k: j for k in choice if k in bodies.JEWELS and pack.with_top(k, choice['top']) == choice[k] and (j := pack.with_top(k, i)) is not None}       # a jacket worn as a jewel goes with its top
        try: p = Project(pack.pack_path, ch, goal, tell, pack.internal).convert_all(); s = sum(p.check(f)[1] for f in p.shape_list) / len(p.shape_list)
        except ValueError as e: error = e; continue       # this variant cannot be read: the others may work
        if best is None or s < min(r)[0]: best = p       # only one outfit is kept in memory
        r.append((s, i)); p = None
    if not r: raise error
    best.say = best.T.say = say; best.T.tick = getattr(say, 'tick', lambda: None); return best, sorted(r)


def _same_variants(d):
    """Variants of a saved outfit, even if the author reordered them. The edits only make sense on the same models."""
    pack = Pack(d['source'], d.get('member')); choice = dict(d['choice'])
    for p, h in (d.get('prints') or {}).items():
        l = range(len(pack.options.get(p, []))); i = next((i for i in sorted(l, key=lambda i: i != choice[p]) if pack.fingerprint(p, i) == h), None)
        if i is None: raise ValueError(txt('The mod has changed since this conversion: “{variant}” is different. Convert it again from the home page.', variant=d['variants'][p]))
        choice[p] = i
    return choice


def _rotate(m, X, Y, T, entry_path):
    """The author's normals and tangents, rotated like the surface."""
    a, b = geo.normals_of(Y, T, entry_path), geo.normals_of(X, T, entry_path); v = np.cross(a, b); c = (a * b).sum(1); k = 1 / np.maximum(1 + c, .05)
    def r(n): return geo.unit(n * c[:, None] + np.cross(v, n) + v * ((v * n).sum(1) * k)[:, None])
    return r


def model(s, place, shape_name):
    """Rebuild a model: the fabric on the new body, with the skin of the author moved with it. If the texture layouts differ, the skin of the new body replaces it."""
    T, X = s.T, s.state(shape_name); ms, info = T.raw_models[place]; out = []; bb = dict(info['bonebb']); weights = {}
    pr = {id(m): (p, k) for p in T.part_list if p.place == place for m, k in zip(p.ms, p.starts)}; skin = moved_skin(s, place, shape_name, X) if T.keeps_skin else {}; nails = False
    for i, m in enumerate(ms):
        if i in skin:
            if bodies.NAILS.search(m.mat) and not _material_available(s, m.mat): nails = True; continue       # nails of the former body: its textures may not be installed any more
            P = skin[i]; n = m.copy(); o = m.P
            if np.abs(P - o).max(initial=0) > 1e-6: _turn(n, m, o, P, m.tris, geo.weld_vertices(o))
            W = _skin_weights(T, m, P, shape_name)
            if W is not None: n.set_weights(*W)
            out.append(n); continue
        if id(m) not in pr: continue
        p, k = pr[id(m)]; q = slice(k, k + m.vc); x = X[p.id]; n = m.copy()
        if np.abs(x - p.Y).max() > 1e-6:
            tr = _rot.get(p.id) or _rotate(m, x, p.Y, p.T, p.fabric.w); _rot[p.id] = tr; n.set(0, x[q])
            def turned(v): z = np.zeros((len(p.Y), 3)); z[q] = v; return tr(z)[q]
            _directions(n, m, turned)
        if p.id not in weights: weights[p.id] = _follow_body(T, p, shape_name, x)
        if weights[p.id] is not None: names, W = weights[p.id]; n.set_weights(names, W[q])
        out.append(n)
    _rot.clear()
    if not T.keeps_skin and T.skins.get(place) is not None: out += _new_skin(s, place, shape_name, X, bb)
    elif nails:       # the nails of the new body instead
        for pl in ('glv', 'sho') if place not in ('glv', 'sho') else (place,):
            b, i2 = mdl.read(T.cat.raw_model(T.piece(pl, shape_name))); bb |= i2['bonebb']; out += [m for m in b if m.vc and len(m.tris) and bodies.NAILS.search(m.mat)]
    if not out: raise ValueError(txt('There is nothing to write for this part.'))
    return mdl.write(out, bb)


def _directions(n, m, turned):
    """Normals and tangents of a mesh, turned like its surface."""
    if m.el(3): n.set(3, turned(m.get(3)[:, :3]))
    for u in (5, 6):
        if m.el(u): e = m.get(u); n.set(u, np.c_[turned(e[:, :3] * 2 - 1) * .5 + .5, e[:, 3]] if m.el(u)[2] in (8,) else np.c_[turned(e[:, :3]), e[:, 3:]])
def _turn(n, m, before, after, T, weld): n.set(0, after); _directions(n, m, _rotate(m, after, before, T, weld))
def _material_available(s, mat):
    """Does the pack, or one of the pieces of the new body, bring this material?"""
    n = mat.split('/')[-1].lower(); T = s.T
    if any(x.split('/')[-1] == n for x in s.pack.provided_paths('.mtrl')): return True
    if not hasattr(T, 'known_materials'): T.known_materials = {m.mat.split('/')[-1].lower() for e in (*T.goal['top'].values(), *(T.goal[p] for p in ('dwn', 'glv', 'sho'))) for m in mdl.read(T.cat.raw_model(e))[0]}
    return n in T.known_materials


def moved_skin(s, place, shape_name, X, tuck=True):
    """{number of the mesh: positions} for the skin shipped by the mod, on the new body, pushed below the fabric where it did not come out in the original."""
    T = s.T; kept = T.__dict__.setdefault('moved', {}); r = {}
    for i, m in enumerate(T.raw_models[place][0]):
        if not m.vc or not len(m.tris) or not SKIN.search(m.mat): continue
        k = place, i, shape_name
        if k not in kept: kept[k] = T.move_skin(m, shape_name)
        P = kept[k]
        if tuck and bodies.BARE.search(m.mat) and np.abs(P - m.P).max(initial=0) > 1e-5:
            o = 'before', place, i
            if o not in kept: kept[o] = np.linalg.norm(_tuck(s, {p.id: p.Y for p in T.part_list}, place, m.P, m.tris) - m.P, axis=1) > 1e-4
            Q = _tuck(s, X, place, P, m.tris); P = np.where(kept[o][:, None], P, Q); P = _stay_covered(s, X, place, i, m, P)
        r[i] = P
    return r


def _stay_covered(s, X, place, i, m, P):
    """Skin that was hidden behind the fabric in the original stays behind it, even where a larger chest now goes through: nobody sees how far it is pushed back."""
    T = s.T; kept = T.__dict__['moved']; k = 'covered', place, i, tuple(sorted(p.id for p in T.part_list if p.place == place)); f = geo.Fabric(m.P, m.tris)
    def front(Y, P, reach, back):       # signed distance to the fabric met along the normal: > 0 when the fabric is in front
        tris = np.concatenate([p.T + n for p, n in zip(T.part_list, np.cumsum([0] + [len(p.Y) for p in T.part_list])) if p.place == place]); N = geo.unit(f.smooth_out(f.average(geo.normals_of(P, m.tris, f.w)), 6)); Q = f.average(P); A, B, C = Y[tris].transpose(1, 0, 2); step = max(.004, reach / 5); r = np.full(len(Q), np.nan); g = geo.Grid((A + B + C) / 3, .02)
        n = np.cross(B - A, C - A); area = np.maximum((n * n).sum(1), 1e-18)
        for h in np.arange(reach, -back - 1e-9, -step):       # from the outside inwards: the outermost fabric
            q = Q + h * N; j, d = g.closest(q); ok = (j >= 0) & np.isnan(r)
            if not ok.any(): continue
            for _ in range(1):
                den = (n[j] * N).sum(1); t = np.where(np.abs(den) > 1e-12, ((A[j] - Q) * n[j]).sum(1) / np.where(np.abs(den) > 1e-12, den, 1), np.nan); H = Q + t[:, None] * N
                a = np.stack([(np.cross(b - a, H - a) * n[j]).sum(1) for a, b in ((A[j], B[j]), (B[j], C[j]), (C[j], A[j]))], 1).min(1) / area[j]; hit = ok & (a > -.35) & (t <= reach) & (t >= -back) & (np.abs(den) / np.sqrt(area[j]) > .3); r[hit] = t[hit]
        return r, N
    if k not in kept: r, _ = front(np.concatenate([p.Y for p in T.part_list]), m.P, .03, .002); c = r > -.0004; kept[k] = c & (f.neighbours((~c).astype(float)) == 0)       # not the rim, which shows
    c = kept[k]
    if not c.any(): return P
    r, N = front(np.concatenate([X[p.id] for p in T.part_list]), P, .002, .035); out = c & (r < .0008); v = np.where(out, np.clip(.0012 - np.nan_to_num(r), 0, .036), 0.)
    if not out.any(): return P
    w = np.maximum(v, f.smooth_out(v, 3, np.where(c, 1., 0.))) * c; return P - (w[:, None] * N)[f.w]


def skin_view(s, shape_name, X, tuck=True):
    """Skin of the result, as in the created pack: points and triangles."""
    T = s.T
    P = []; F = []; n = 0; whole = T.goal_pieces(shape_name)
    if not T.keeps_skin:
        for pl in s.choice:
            for m in _new_skin(s, pl, shape_name, X, {}, True) if T.skins.get(pl) is not None else (): P.append(m.P); F.append(m.tris + n); n += m.vc
        for j, pl in enumerate(bodies.PLACES):
            if pl not in s.choice and not _carried(T, j): P.append(whole[j]['P']); F.append(whole[j]['T'] + n); n += len(P[-1])
        return (np.concatenate(P), np.concatenate(F)) if P else (np.zeros((0, 3)), np.zeros((0, 3), int))
    for j, pl in enumerate(bodies.PLACES + bodies.JEWELS):
        if pl in s.choice:
            for i, x in moved_skin(s, pl, shape_name, X, tuck).items(): P.append(x); F.append(T.raw_models[pl][0][i].tris + n); n += len(x)
        elif j < 4 and not _carried(T, j): P.append(whole[j]['P']); F.append(whole[j]['T'] + n); n += len(P[-1])
    return (np.concatenate(P), np.concatenate(F)) if P else (np.zeros((0, 3)), np.zeros((0, 3), int))
def _carried(T, j):
    """Is this piece of the body already part of another garment, as the legs in a dress?"""
    kept = T.__dict__.setdefault('carried', {})
    if j not in kept: q = T.pieces[j]['P'][::9]; l = [k['P'] for k in T.skins.values() if k is not None]; kept[j] = bool(l) and float((geo.Grid(np.concatenate(l), .02).closest(q)[1] < .008).mean()) > .4
    return kept[j]


def _new_skin(s, place, shape_name, X, bb, quick=False):
    """Skin of the new body, without what the author had removed under the fabric. quick: for the preview, leaves the skin nobody can see anyway."""
    T = s.T; skin = T.skins[place]; Sp = geo.Surface(skin['P'], skin['T'], None, .03); fabric = _covered(s, X, place); out = []
    for j, pl in enumerate(bodies.PLACES):
        if pl != place:           # a dress may also carry the legs, trousers may carry the feet
            _, d = Sp.g.closest(T.pieces[j]['P'][::7])
            if pl in s.choice or (d < .004).mean() < .3: continue
        b, i2 = mdl.read(T.cat.raw_model(T.piece(pl, shape_name))); bb |= i2['bonebb']; goal = T.goal_pieces(shape_name)[j]; a = 0
        for k, m in enumerate(bodies.skin_meshes(b)):
            m = m.copy(); P = goal['P'][a:a + m.vc]; a += m.vc; o = m.P
            if np.abs(P - o).max() > 1e-6: _turn(m, m.copy(), o, P, m.tris, geo.weld_vertices(o))
            a2 = _missing(s, place, shape_name, (pl, k), m, Sp); m.set(0, _tuck(s, X, place, m.P, m.tris)); m.set(0, m.P if quick else _room_for_bust(s, X, place, shape_name, m)); c, front = _cache(s, shape_name, m, a2, fabric, quick); rim = front[m.tris].any(1); kept = np.flatnonzero(rim); rim[kept[_in_an_opening(m.P, m.N, m.tris[kept], fabric[0])]] = False       # no rim of skin in front of the fabric, but no hole in a neckline or above a belt
            m.keep_tris(~(c[m.tris].all(1) & ~front[m.tris].any(1) | rim))
            if len(m.tris): out.append(mdl.compact(m))
    return out


def _weights_at(p, S, Q, G, names):
    """Bone weights of a body just below points Q (one column per name), and the distance to it."""
    i, d = S.g.closest(Q, lambda a, b: (G[a] * S.G[b]).sum(1) > .15); j = np.maximum(i, 0); C = np.einsum('nk,nkc->nc', S.B[j], p['W'][S.I[j]]); r = np.zeros((len(Q), len(names)))
    for q, b in enumerate(p['bone_names']): r[:, names.index(b)] += C[:, q]
    return r, np.where(i < 0, np.inf, d)


def _skin_weights(T, m, P, shape_name):
    """The author's weights, corrected by what changes between the two bodies at the same spot. None: nothing changes."""
    a, b = T.src, T.target_whole(shape_name)
    if a['P'].shape == b['P'].shape and a['W'].shape == b['W'].shape and np.abs(a['W'] - b['W']).max() < .004: return None
    names = sorted({*m.bones, *a['bone_names'], *b['bone_names']}); own = m.weights(names); G = bodies.regions(own, names)
    if bodies.BARE.search(m.mat):
        def at(p): I, B, ok = bodies.Flat.of(p)(m.UV, m.P[:, 0]); w = np.zeros((m.vc, len(names))); w[:, [names.index(n) for n in p['bone_names']]] = np.einsum('nk,nkc->nc', B, p['W'][I]); return w, ok
        (A, k), (B, l) = at(a), at(b); ok = k & l
    else:
        if not hasattr(T, 'whole_surface'): T.whole_surface = {}
        if shape_name not in T.whole_surface: T.whole_surface[shape_name] = geo.Surface(b['P'], b['T'], bodies.neighbour_regions(bodies.regions(b['W'], b['bone_names'])))
        (A, d), (B, e) = _weights_at(a, T.Ssrc, m.P, G, names), _weights_at(b, T.whole_surface[shape_name], P, G, names); ok = (d < .02) & (e < .02)
    return _settled(names, own, (B - A) * ok[:, None])


def _settled(names, own, change):
    if np.abs(change).max(initial=0) < .01: return None
    W = np.maximum(own + change, 0); W[W < .004] = 0; return names, W / np.maximum(W.sum(1, keepdims=True), 1e-9)


BODY = re.compile(r'(j|iv|ya)_(kosi|sebo|c_mune|mune|kubi|sako|ude|asi|shiri|fukubu|daitai|nitoukin|heso|hara|koshi)(_|$)|n_(hkata|hhiji)_')
def _follow_body(T, p, shape_name, x):
    """Bone weights of the fabric: those of the author, plus what changes between the two skins just below. Otherwise skin and fabric part as soon as the character breathes.
    None: nothing changes. Away from the skin, and for skirt bones, the author's weights are kept."""
    c, S = T.target(shape_name); names = sorted({*p.bone_weights, *T.src['bone_names'], *c['bone_names']}); own = np.stack([p.bone_weights.get(b, np.zeros(len(x))) for b in names], 1)
    A, d0 = _weights_at(T.src, T.Ssrc, p.Y, p.G, names); B, d1 = _weights_at(c, S, x, p.G, names); free = np.array([bool(BODY.match(b)) for b in names]); f = p.fabric
    k = np.clip((.030 - np.maximum(d0, d1)) / .022, 0, 1); k = k * k * (3 - 2 * k) * (1 - np.clip(p.G[:, 5] + p.G[:, 6], 0, 1)) * own[:, free].sum(1); k = f.smooth_out(f.average(k), 3)[f.w]       # full up to 8 mm from the skin, none beyond 30 mm; a shoe does not follow each toe
    V = np.where(np.isfinite(np.maximum(d0, d1))[:, None], B - A, 0) * free * k[:, None]; chest = np.array(['mune' in b for b in names])
    if chest.any(): V = _follow_chest(own, V, B, d1, chest, free)
    V = f.smooth_out(f.average(V), 3)[f.w]; r = p.rigid[f.lab][f.w]
    if r.any(): l = f.lab[f.w]; n = np.maximum(np.bincount(l), 1); V[r] = np.stack([np.bincount(l, V[:, q]) for q in range(V.shape[1])], 1)[l[r]] / n[l[r]][:, None]       # buckles and beads move as one block
    return _settled(names, own, V)


BUST = 1.08, 1.20, 1.184       # largest bust the game offers: size along the three axes of the chest bones
def _largest_bust(P, names, W):
    """Points once the player has picked the largest bust. names, W: bones and weights of the points."""
    *_, bones, rest = bodies._rest(); R = P.copy()
    for c in ('_l', '_r'):
        w = W[:, [k for k, n in enumerate(names) if 'mune' in n and n.endswith(c)]].sum(1); M = rest[bones.index('j_mune' + c)]; A = M[:3, :3]; R += w[:, None] * ((P - M[:3, 3]) @ (A @ np.diag(BUST) @ np.linalg.inv(A) - np.eye(3)).T)
    return R


def _room_for_bust(s, X, place, shape_name, m):
    """Skin positions once what would go through the fabric with the largest bust is pushed below it: between the corners of a large triangle the breast bulges more than the fabric."""
    W = m.weights()
    if not W[:, [k for k, n in enumerate(m.bones) if 'mune' in n]].any(): return m.P
    Y = {}
    for p in s.T.part_list:
        if p.place != place: Y[p.id] = X[p.id]; continue
        r = _follow_body(s.T, p, shape_name, X[p.id]) or (list(p.bone_weights), np.stack(list(p.bone_weights.values()), 1)); Y[p.id] = _largest_bust(X[p.id], *r)
    P = _largest_bust(m.P, m.bones, W); return m.P + _tuck(s, Y, place, P, m.tris) - P


def _follow_chest(own, V, B, d, chest, free):
    """The same change of weights V, except that fabric close to the breast moves exactly like it. The author fitted it on the flat chest of a man, where it often hung far away: only its distance d to the new skin counts.
    Otherwise the breast comes out of the fabric as soon as it moves, or when the player picks a larger bust. free: bones of the body; skirts, capes and hair keep the author's weights. B: weights of the skin."""
    k = np.clip((.030 - d) / .014, 0, 1); k = (k * k * (3 - 2 * k))[:, None]; W = np.maximum(own + V, 0); total = np.maximum((own + V)[:, free].sum(1, keepdims=True), 0); C = (1 - k) * W * chest + k * B * chest * total; rest = W * (free & ~chest)
    return np.where(free, C + rest * (total - C.sum(1, keepdims=True)) / np.maximum(rest.sum(1, keepdims=True), 1e-9) - own, V)


_rot = {}
def _shown_fabric(s, X, place):
    """Fabric of the pieces that the mod shows by default."""
    tris = []; Y = []; n = 0; switches = toggles.read(s.pack, s.choice)
    for p in s.T.part_list:
        if p.place == place: tris.append(p.T[toggles.visible(p, *switches)] + n); Y.append(X[p.id]); n += len(p.Y)
    return (np.concatenate(Y), np.concatenate(tris)) if tris else (np.zeros((0, 3)), np.zeros((0, 3), int))


def _tuck(s, X, place, P, T):
    """Skin positions once the small bumps that go through the fabric (tip of the chest) are pushed just below it. Only the pieces that the mod shows by default count: a piece that is off at first must not leave its mark on bare skin."""
    Y, tris = _shown_fabric(s, X, place)
    if not len(tris): return P
    t = geo.Fabric(P, T); N = geo.unit(t.smooth_out(t.average(geo.normals_of(P, T, t.w)), 6)); Q = t.average(P); start = Q.copy(); base = t.smooth_out(start, 12)       # normals of the chest, not of the tip itself
    size = np.linalg.norm(Y[tris] - np.roll(Y[tris], 1, 1), axis=2).max(1); _, d = geo.Grid(Q, .03).closest(Y[tris].mean(1)); tris = tris[d < np.minimum(.012 + .6 * size, .03)]
    if not len(tris): return P
    F = Y[tris]; n = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]); area = (n * n).sum(1); B = np.array([(a, b, 6 - a - b) for a in range(7) for b in range(7 - a)]) / 6; g = geo.Grid(np.einsum('sk,nkc->nsc', B, F).reshape(-1, 3), .012); f0 = geo.unit(n); todo = np.arange(len(Q))
    for turn in range(8):
        at = (Q if turn % 2 == 0 else base)[todo]; M = N[todo]       # the tip itself, then the place it stands on
        i, _ = g.closest(at + .001 * M); j = np.maximum(i, 0) // len(B); f = f0[j] * np.where((f0[j] * M).sum(1) < 0, -1., 1.)[:, None]; e = ((Q[todo] - F[j, 0]) * f).sum(1); q = at - ((at - F[j, 0]) * f).sum(1)[:, None] * f
        inside = np.min([(np.cross(F[j, b] - F[j, a], q - F[j, a]) * n[j]).sum(1) for a, b in ((0, 1), (1, 2), (2, 0))], 0) > -.2 * area[j]; k = (i >= 0) & inside & (e > -.0006) & (e < .009) & ((f * M).sum(1) > .4) & (np.linalg.norm(Q[todo] - at, axis=1) < .009)
        Q[todo[k]] -= ((e + .001)[:, None] * f)[k]
        if turn == 0: todo = np.flatnonzero(t.neighbours(t.neighbours(k.astype(float)) + k) + k > 0)       # only around what sticks out
        if not len(todo): break
    v = Q - start; long = np.linalg.norm(v, axis=1) > .012; v[long] = 0; return P + v[t.w]


def _covered(s, X, place):
    """Surface of the fabric, and of the fabric that hides the skin for sure: chosen with "Hide the skin below", or opaque and in the same model."""
    P = s.T.part_list; f = lambda l: geo.Surface(np.concatenate([X[p.id] for p in l]), np.concatenate([p.T + k for p, k in zip(l, np.cumsum([0] + [len(p.Y) for p in l]))]), None, .02) if l else None
    force = {i for o in s.edits[:s.pos] if o['tool'] == 'hide_skin' for i in o['ids']}; tris = []
    for p, k in zip(P, np.cumsum([0] + [len(p.Y) for p in P])):
        if p.id in force: tris.append(p.T + k)
        elif p.place == place:
            if not hasattr(p, 'opaque'): p.opaque = opacity.opaque(s.pack, p, s.pack.always_shown(place, s.pack.options[place][s.choice[place]]['eq']))
            tris.append(p.T[p.opaque] + k)
    tris = np.concatenate(tris) if tris else (); return f(P), geo.Surface(np.concatenate([X[p.id] for p in P]), tris, None, .02) if len(tris) else None


def _missing(s, place, shape_name, k, m, Sp):
    """How far each point of the new skin is from the skin shipped by the mod, brought back to the old body. Kept: the edits change nothing to it."""
    C = s.T.field(shape_name); kept = C.__dict__.setdefault('missing', {}); k = place, *k
    if k not in kept:
        G = bodies.regions(m.weights(), m.bones); d = geo.d2(m.P, C.X) + np.where(G.astype('f4') @ C.G.astype('f4').T > .3, 0, .09); n = np.argpartition(d, 4, 1)[:, :4]; w = 1 / (np.take_along_axis(d, n, 1) + 1e-6); w /= w.sum(1, keepdims=True); kept[k] = Sp.g.closest((w[..., None] * C.Y[n]).sum(1))[1]
    return kept[k]


def _in_an_opening(P, N, T, fabric, sunk=.012):
    """Skin triangles that would still be seen once pushed well below the fabric: they show through a neckline or a slit. In front of a closed garment, the fabric would hide them."""
    if not len(T) or fabric is None: return np.zeros(len(T), bool)
    if not hasattr(fabric, 'screen'): fabric.screen = geo.screen_points(fabric.triangles, .004)       # the same fabric for each piece of skin
    k = 3; B = np.array([(a, b, k - a - b) for a in range(k + 1) for b in range(k + 1 - a)]) / k; n = geo.unit(np.einsum('sk,nkc->nsc', B, N[T]).reshape(-1, 3)); p = np.einsum('sk,nkc->nsc', B, P[T]).reshape(-1, 3) - sunk * n
    i, d = geo.Grid(P, .02).closest(p); thick = (i < 0) | (d > .6 * sunk)       # never in a finger: that deep, it is already the other side
    return (thick & geo.seen_from_outside(p, n, [(fabric.screen, 0.)], pixel=.004)).reshape(len(T), -1).any(1)


VIEWS = 160       # the gap between an armhole and the arm only shows from a few directions
def _cache(s, shape_name, m, a, fabric, quick=False):
    """Skin vertices to remove: missing from the mod's skin and covered by fabric, or requested by the user; and those missing from it that would come out in front of the fabric."""
    P, N = m.P, m.N; t = geo.Fabric(P, m.tris); r = np.zeros(len(P), bool)
    def behind(S, depth, aside=.006):
        """The fabric runs just below this skin: the author, who fitted it tighter than the body, had removed the skin there."""
        if S is None: return np.zeros(len(P), bool)
        r = np.zeros(len(P), bool)
        for h in np.arange(0, depth, .005): i, _ = S.g.closest(P - h * N); v = S.P[np.maximum(i, 0)] - P; z = (v * N).sum(1); r |= (i >= 0) & (z <= 0) & (z > -depth) & (np.linalg.norm(v - z[:, None] * N, axis=1) < aside)
        return r
    def covers(S, h, P=P, N=N, aside=.006):
        if S is None: return np.zeros(len(P), bool)
        i, e = S.g.closest(P + .35 * h * N); j = np.maximum(i, 0); v = S.P[j] - P; z = (v * N).sum(1); return (i >= 0) & (z > -.001) & (z < h) & (np.linalg.norm(v - z[:, None] * N, axis=1) < aside)
    def hidden(S, h):
        """Covered closely, and invisible from every side: at a waistband, between two straps or at an armpit one can see below the fabric."""
        c = covers(S, h); T = m.tris[c[m.tris].any(1)]
        if not len(T): return c
        k = 5; B = np.array([(a, b, k - a - b) for a in range(k + 1) for b in range(k + 1 - a)]) / k; p = np.einsum('sk,nkc->nsc', B, P[T]).reshape(-1, 3); n = geo.unit(np.einsum('sk,nkc->nsc', B, N[T]).reshape(-1, 3)); body = s.T.target(shape_name)[1]
        seen = geo.seen_from_outside(p, n, [(S.triangles, 0.), (body.triangles, .004)], VIEWS).reshape(len(T), -1).any(1); c[T[seen].ravel()] = False; return c
    low = t.average(behind(fabric[0], .022).astype(float)) > 0; f = low & (t.average((a > .008).astype(float)) > .5)
    for _ in range(3): f |= low & (t.neighbours(f.astype(float)) > 0)       # and the few points around it, that are in front of the fabric too
    front = f[t.w]; r = (a > .014) & covers(fabric[0], .02) | front
    if not quick: r |= hidden(fabric[1], .012)
    f = t.average(r.astype(float)); f = np.minimum(f, 1 - (t.neighbours((f < .99).astype(float)) > 0)); return f[t.w] > .99, t.average(front.astype(float))[t.w] > .5
