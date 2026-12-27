"""Read a Penumbra pack (.pmp v3 or v4, or a .zip containing one) and write the converted pack."""
import copy, hashlib, io, json, os, re, shutil, tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import numpy as np
from . import bodies, mdl
from .bodies import JEWELS, PLACES, menu_order
from .language import txt
NAMES = dict(top='Top', dwn='Legs', glv='Gloves', sho='Shoes', ear='Earrings', nek='Necklace', wrs='Bracelets', ril='Left ring', rir='Right ring'); SLOTS = dict(top='Body', glv='Hands', dwn='Legs', sho='Feet', ear='Ears', nek='Neck', wrs='Wrists', ril='LFinger', rir='RFinger')
SIZES = {(True, False): ('Chest size', 'Choose the same chest as your body.'), (False, True): ('Legs size', 'Choose the same legs as your body.'), (True, True): ('Chest and legs size', 'Choose the same chest and legs as your body.')}
KEY = re.compile(r'^chara/(?:equipment|accessory)/([ea]\d{4})/model/c0101\1_(top|glv|dwn|sho|ear|nek|wrs|ril|rir)\.mdl$', re.I); OTHER_WOMEN = ('Highlander', 'Elezen', 'Miqote', 'Roegadyn', 'AuRa', 'Viera', 'Hrothgar')
MODEL_BIT = dict(top=8, glv=32, dwn=128, sho=512, ear=2, nek=8, wrs=32, rir=128, ril=512)       # “this race has a model of its own”, in the race table of the game
MATERIAL = re.compile(rb'(mt_c\d{4}[ea]\d{4}_[\w-]+\.mtrl)\0', re.I); norm = lambda n: n.replace('\\', '/').lower()


def carriers(g):
    """Objects of the group that carry files: options, or containers of a combining group."""
    return g.get('Containers') if g.get('Type') == 'Combining' and g.get('Containers') else g.get('Options') or []


def _words(o): return re.sub(r'[_+]', ' ', f"{o['group'].get('Name') or ''} {o['title']}".lower())
def _style(o):
    """What is left of the name of a variant without the body and the size: two variants of one garment give the same text."""
    return re.sub(r'[\W_]+', '', re.sub(r'\btbse\b( ?-? ?[xzqh]\b)?|\bhr ?3\b|\b(x-?)?(small|medium|large)\b|\b(xs|s|m|l|xl)\b|\b(mid|high)lander\b', ' ', _words(o)))
def top_rank(o):
    """How promising a top is (lowest first): TBSE itself, then a variant that does not say, then the bodies derived from it, the most muscular last."""
    n = _words(o); m = re.search(r'\btbse\b(?: ?-? ?([xzqh])\b)?', n)
    return (0 if m and not m[1] else 1 if not m else dict(x=2).get(m[1], 3)) + .5 * bool(re.search(r'\bs\b|small', n)) + 10 * bool(re.search(r'buff|bara|hunk|thicc|chonk|\bq25\b|highlander|lalafell|\bhr ?3\b', n) and not re.search('midlander', n))


def _footprint(model, n=48):
    """Areas of the textures used by the fabric of a model, per material. They do not depend on the body the garment is made for."""
    k = 4; B = np.array([(i, j, k - i - j) for i in range(k + 1) for j in range(k + 1 - i)]) / k; r = {}
    for m in mdl.read(model)[0]:
        if m.vc and len(m.tris) and 'b0001_' not in m.mat.lower() and m.el(4): c = (np.einsum('sk,nkc->nsc', B, m.UV[m.tris]) % 1 * n).astype(int) % n; r.setdefault(m.mat, np.zeros((n, n), bool))[c[..., 1], c[..., 0]] = True
    return r
def _extra(a, b):
    """Share of footprint a that is missing from b, give or take one cell."""
    lost = 0
    for k, g in a.items():
        w = b.get(k)
        if w is not None: w = np.any([np.roll(w, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
        lost += g.sum() if w is None else (g & ~w).sum()
    return lost / max(sum(g.sum() for g in a.values()), 1)


def _packs(z): return [n for n in z.namelist() if norm(n).endswith('.pmp') and not norm(n).split('/')[-1].startswith('._')]       # macOS adds “._” files that are not packs
def packs_inside(f):
    """Packs in a .zip, without unpacking anything. [None]: the .zip is itself a pack."""
    with ZipFile(f) as z: return [None] if 'meta.json' in {norm(n) for n in z.namelist()} else _packs(z)


class Pack:
    def __init__(self, pack_path, member=None, title=None):
        """member: exact name of the pack to read inside a .zip that contains several. title: only for a pack already in memory."""
        f = pack_path if title else Path(pack_path); self.pack_path = Path(title) if title else f; self.inside = []; self.internal = None; self.borrowed = {}; self._garments = {}
        z = ZipFile(f)
        if 'meta.json' not in {norm(n) for n in z.namelist()}:
            pm = _packs(z)
            if not pm and any(n.lower().endswith(('.ttmp2', '.ttmp', '.mpl')) for n in z.namelist()): raise ValueError(txt('This mod is in the old TexTools format (.ttmp2). Import it into Penumbra, export it from there as a .pmp, then open that file.'))
            if not pm: raise ValueError(txt('This file is not a Penumbra pack (.pmp).'))
            if member is not None and member not in pm: raise ValueError(txt('This file no longer contains “{name}”.', name=member))
            self.inside = pm; n = min(pm, key=lambda n: top_rank(dict(group={}, title=Path(n).stem))) if member is None else member; self.internal = n
            with z: z = ZipFile(io.BytesIO(z.read(n)))
        self.z = z; self.part_names = {norm(n): n for n in z.namelist()}; js = lambda n: json.loads(z.read(self.part_names[n]).decode('utf-8-sig')); self.meta = js('meta.json')
        if self.meta.get('FileVersion') == 4: self.problem = self.meta.get('DefaultData') or {}; self.groups = self.meta.get('Groups') or []
        else: self.problem = js('default_mod.json') if 'default_mod.json' in self.part_names else {}; self.groups = [js(n) for n in sorted(self.part_names) if re.fullmatch(r'group_[^/]+\.json', n)]
        self.title = self.meta.get('Name') or self.pack_path.stem; self.options = {}; self.notice = []
        for g in [dict(Name='', Options=[self.problem])] + self.groups:
            for i, o in enumerate(carriers(g)):
                for k, v in (o.get('Files') or {}).items():
                    m = KEY.match(norm(k))
                    if m and norm(v) in self.part_names:
                        title = o.get('Name') or (g['Name'] and f"{g['Name']} {i + 1}") or txt('Single model'); self.options.setdefault(m[2].lower(), []).append(dict(title=title, group=g, option=o, entry_path=norm(k), file_path=self.part_names[norm(v)], eq=m[1].lower()))
        if 'ear' in self.options and any(self._on_the_head(o) for o in self.options['ear']): del self.options['ear']; self.notice.append(txt('The earrings in this pack are not converted.'))       # the bodies have no head to follow
        if not self.options: raise ValueError(txt('This pack contains no clothing for the common male model (Midlander). Crossweave only converts that kind of clothing.'))
        if self.provided(lambda k: bool(re.search(r'/model/c0201[ea]\d{4}_(' + '|'.join(self.options) + r')\.mdl$', k))): self.notice.append(txt('The author already made a female model for this outfit. The converted one replaces it in the new pack.'))

        self._complete()

    def _complete(self):
        """Some packs only contain 3D models and rely on the textures of another pack. Without its materials a garment is invisible in game:
        take them from a pack of the same .zip, otherwise tell the user."""
        wanted = {m.decode().lower() for l in self.options.values() for n in {o['file_path'] for o in l} for m in MATERIAL.findall(self.read(n))}; own = {n.split('/')[-1] for n in self.provided_paths('.mtrl')}
        if own: wanted = {m for m in wanted if not re.search(r'_[a-z]\.mtrl$', m)}       # one-letter names exist in the game
        wanted -= own; best = None; self.helper = None
        if not wanted: return
        for n in [n for n in self.inside if n != self.internal]:
            try:
                with ZipFile(self.pack_path) as z: p = Pack(io.BytesIO(z.read(n)), title=Path(n).stem)
            except Exception: continue
            k = (len(wanted & {x.split('/')[-1] for x in p.provided_paths('.mtrl')}), -len(p.title))
            if k[0] and (best is None or k > best[0]): best = k, p
        if best:
            p = best[1]; self.helper = p; self.notice.append(txt('This pack lacks some of its textures: I take them from “{name}”, in the same file.', name=p.title)); done = set(); chosen = []; places = {(SLOTS[k], int(o['eq'][1:])) for k, l in self.options.items() for o in l}
            for g in [dict(Options=[p.problem])] + p.groups:
                for o in carriers(g):
                    m = {norm(k).split('/')[-1] for k in o.get('Files') or {}} & wanted
                    if m - done: done |= m; chosen.append(o)
            F = self.problem.setdefault('Files', {}) if self.problem.get('Files') is not None else self.problem.__setitem__('Files', {}) or self.problem['Files']; M = self.problem['Manipulations'] = list(self.problem.get('Manipulations') or []); taken = {norm(k) for k in self.provided_paths('')}
            for o in chosen:
                for k, v in (o.get('Files') or {}).items():
                    if norm(k).endswith('.mdl') or norm(k) in taken or norm(v) not in p.part_names: continue
                    a = 'textures/' + norm(v); self.part_names[a] = a; self.borrowed[a] = p, p.part_names[norm(v)]; F[k] = a
                M += [m for m in o.get('Manipulations') or [] if m.get('Type') in ('Imc', 'Eqp')]
            if not any(g.get('Type') == 'Imc' for g in self.groups): self.groups = self.groups + [g for g in p.groups if g.get('Type') == 'Imc' and ((g.get('Identifier') or {}).get('EquipSlot'), int((g.get('Identifier') or {}).get('PrimaryId') or 0)) in places]
            wanted -= done
        if any(not re.search(r'_[a-z]\.mtrl$', m) for m in wanted): self.notice.append(txt('Textures are missing from this pack: the outfit would be invisible in game. Also install and enable the original mod it is based on.'))

    def provided_paths(self, end): return {norm(k) for o in [self.problem] + [o for g in self.groups for o in carriers(g)] for k in (o.get('Files') or {}) if norm(k).endswith(end)}
    def read(self, n):
        """Content of a file of the pack, or of a texture borrowed from its companion."""
        p, m = self.borrowed.get(n, (self, n)); return p.z.read(m)
    def _on_the_head(self, o):
        try: ms, _ = mdl.read(self.raw_model(o))
        except Exception: return True
        ms = [m for m in ms if m.vc]; return not ms or sum(m.weights([b for b in m.bones if re.match(r'j_(kao|mimi|f_|kami)|n_ear|j_ex_h', b)]).sum() for m in ms) > .5 * sum(m.vc for m in ms)
    def with_top(self, place, i):
        """The jewel shipped in the same option as top i (a jacket made for that body), if any."""
        return next((j for j, o in enumerate(self.options[place]) if o['option'] is self.options['top'][i]['option']), None)
    def provided(self, wanted):
        """Files of this pack, in any option, that replace the game paths accepted by wanted."""
        r = {norm(v) for o in [self.problem] + [o for g in self.groups for o in carriers(g)] for k, v in (o.get('Files') or {}).items() if wanted(norm(k).lower())}; return [self.part_names[n] for n in r if n in self.part_names]
    def always_shown(self, place, eq):
        """Letters of the optional pieces (atr_dv_a -> a) that this pack always displays: never switched off by one of its options."""
        same = lambda d: int(d.get('PrimaryId') or 0) == int(eq[1:]) and d.get('EquipSlot') == SLOTS[place]; masks = []
        if any(g.get('Type') == 'Imc' and same(g.get('Identifier') or {}) for g in self.groups): return ''
        for o in [self.problem] + [o for g in self.groups for o in carriers(g)]:
            for m in o.get('Manipulations') or []:
                d = m.get('Manipulation') or {}
                if m.get('Type') == 'Atr': return ''
                if m.get('Type') == 'Imc' and same(d): e = d.get('Entry'); masks.append(int((e.get('AttributeMask') or 0) if isinstance(e, dict) else e or 0) & 1023)
        return ''.join(c for i, c in enumerate('abcdefghij') if masks and all(k >> i & 1 for k in masks))
    def raw_model(self, o): return self.read(o['file_path'])
    def fingerprint(self, place, i): return hashlib.md5(self.raw_model(self.options[place][i])).hexdigest()
    def empty_option(self, o):
        """The "None" choice next to option o, if the author provided one: an empty option that really removes the garment."""
        g = o['group']; same = [x for l in self.options.values() for x in l if x['option'] is o['option']]
        if g.get('Type') != 'Single' or len(same) != 1 or any(norm(k) == o['entry_path'] for k in (self.problem.get('Files') or {})): return None
        return next((x for x in g['Options'] if not any(x.get(k) for k in ('Files', 'FileSwaps', 'Manipulations'))), None)
    def region_of(self):
        t = (self.title + ' ' + self.pack_path.name + ' ' + (self.internal or '')).lower(); return 'TBSE' if re.search(r'tbse|body se', t) else None
    def garments(self, place):
        """One number per variant: the same number is the same garment made for another body, another number is a different garment
        (jacket only, jacket and top...). The most complete garment is number 0."""
        if place not in self._garments:
            c = self.options[place]; known = []; r = []
            try:
                for o in c:
                    f = _footprint(self.raw_model(o)); i = next((i for i, k in enumerate(known) if max(_extra(f, k), _extra(k, f)) < .03 and bool(f) == bool(k)), len(known)); r.append(i)
                    if i == len(known): known.append(f)
                rank = sorted(range(len(known)), key=lambda i: -sum(g.sum() for g in known[i].values())); self._garments[place] = [rank.index(i) for i in r]
            except Exception: self._garments[place] = [0] * len(c)       # unreadable model: nothing can be said
        return self._garments[place]
    def suggest(self, place):
        """Suggested variant: the most complete garment, then the most promising top, then medium size, short nails, no muscles, preferably the body of the pack."""
        c = self.options[place]; full = [i for i, g in enumerate(self.garments(place)) if g == 0]
        if place in JEWELS and 'top' in self.options and (j := self.with_top(place, self.suggest('top'))) is not None: return j
        return min(full, key=lambda i: top_rank(c[i]))
    def same_top(self, i, most=4):
        """The same top made for other bodies or sizes, most promising first. Variant i is always included."""
        c = self.options['top']; G = self.garments('top'); seen = {self.fingerprint('top', i)}; r = [i]
        for j in sorted(range(len(c)), key=lambda j: top_rank(c[j])):
            if len(r) < most and c[j]['eq'] == c[i]['eq'] and G[j] == G[i] and _style(c[j]) == _style(c[i]) and (h := self.fingerprint('top', j)) not in seen: seen.add(h); r.append(j)
        return sorted(r, key=lambda j: top_rank(c[j]))

    def write_data(self, dest, choice, models, version, body='', details='', name_suffix=''):
        """models: {place: {shape: bytes}}. choice: {place: index}. Never replaces an existing file."""
        dest = Path(dest)
        if dest.exists(): raise FileExistsError(txt('This file already exists. Choose another name: Crossweave never overwrites a pack.'))
        grabbed = [self.options[p][i] for p, i in choice.items()]; resources = {}
        slot = lambda k: (m := re.search(r'c\d{4}([ea]\d{4})_(top|glv|dwn|sho|ear|nek|wrs|ril|rir)\.mdl$', norm(k))) and (m[1], m[2])
        every = {(o['eq'], p) for p, l in self.options.items() for o in l}
        def ours(k):
            """Any model of a converted garment, or of a garment the user left out: the new pack only dresses women, the men keep the original mod."""
            return slot(k) in every
        def about_ours(m):
            """Race rules of these garments: written again for the women."""
            d = m.get('Manipulation') or {}; return m.get('Type') == 'Eqdp' and any(int(e[1:]) == int(d.get('SetId') or 0) and SLOTS[p] == d.get('Slot') for e, p in every)
        def rules(place, o):
            """Every woman wears the common female model of this garment, and there is one."""
            return [dict(Type='Eqdp', Manipulation=dict(Entry=MODEL_BIT[place] if race == 'Midlander' else 0, Gender='Female', Race=race, SetId=int(o['eq'][1:]), Slot=SLOTS[place])) for race in ('Midlander', *OTHER_WOMEN)]
        female = lambda o: o['entry_path'].replace('c0101', 'c0201')
        def for_women(m):
            """Extra bones that move (a coat, a belt): what is asked for the men is asked for the women too."""
            d = m.get('Manipulation') or {}
            return [m, dict(m, Manipulation=dict(d, Gender='Female'))] if m.get('Type') == 'Est' and d.get('Gender') == 'Male' and d.get('Slot') in ('Body', 'Head') else [m]
        def clean(o):
            o = copy.deepcopy(o); fi = {}
            for k, v in (o.get('Files') or {}).items():
                if ours(k): continue
                n = norm(v)
                if n in self.part_names and '..' not in n.split('/'): resources[self.part_names[n]] = 1; fi[k] = v
            o['Files'] = fi; o['FileSwaps'] = {k: v for k, v in (o.get('FileSwaps') or {}).items() if not ours(k)}
            o['Manipulations'] = [n for m in o.get('Manipulations') or [] if not about_ours(m) for n in for_women(m)]; return o
        base = clean(self.problem); groups = []; merge_into = lambda a, b: (a['Files'].update(b['Files']), a['FileSwaps'].update(b['FileSwaps']), a['Manipulations'].extend(b['Manipulations']))
        optional = {}; taken = [o['group'] for o in grabbed]       # garments that can still be switched off in Penumbra, as in the original
        for p, o in zip(choice, grabbed):
            off = self.empty_option(o)
            if off is not None and sum(g is o['group'] for g in taken) == 1: optional[p] = (o['group'], clean(off), clean(o['option']))
        for g in self.groups:
            t = g.get('Type'); port = carriers(g); has_model = [any(KEY.match(norm(k)) for k in (o.get('Files') or {})) for o in port]
            if any(g is x[0] for x in optional.values()): continue
            if any(has_model) and t in ('Single', 'Combining'):
                for o in port:
                    if any(o is x['option'] for x in grabbed): merge_into(base, clean(o))
                continue
            g = dict(g)
            if t == 'Multi' and (kept := [i for i, o in enumerate(port) if not any(o is x['option'] for x in grabbed)]) != list(range(len(port))):       # a ticked box that brings a converted garment: its textures always come with it
                for o in port:
                    if any(o is x['option'] for x in grabbed): merge_into(base, clean(o))
                on = int(g.get('DefaultSettings') or 0); g['DefaultSettings'] = sum((on >> i & 1) << n for n, i in enumerate(kept)); port = [port[i] for i in kept]; g['Options'] = port
            if t == 'Imc': groups.append(g); continue
            g['Containers' if port is g.get('Containers') else 'Options'] = [clean(o) for o in port]
            if any(o['Files'] or o['FileSwaps'] or o['Manipulations'] for o in g['Containers' if port is g.get('Containers') else 'Options']): groups.append(g)       # choices that no longer do anything are dropped
        dest.parent.mkdir(parents=True, exist_ok=True); fd, tmp = tempfile.mkstemp(dir=dest.parent, suffix='.partial'); os.close(fd)
        try:
            with ZipFile(tmp, 'w', ZIP_DEFLATED, compresslevel=2) as z:
                single = []; switched = []; chest_of, legs_of = (lambda f: getattr(f, 'chest', f)), (lambda f: getattr(f, 'legs', None))
                for place, var in models.items():
                    o = self.options[place][choice[place]]; group, off, on = optional.get(place, (None, None, None)); variants = []; add = lambda t, fi: (t['Files'].update(fi), t['Manipulations'].extend(rules(place, o)))
                    names = {}; several = len(var) > 1
                    for shape_name in menu_order(var):
                        b = var[shape_name]; n = names.get(id(b))
                        if n is None: n = names[id(b)] = f'crossweave/{place}_{re.sub(r"""[\\/:*?"<>|]+""", "_", shape_name)}.mdl'; z.writestr(n, b)       # sizes that share a model share the file
                        fi = {q: n.replace('/', '\\') for q in (female(o),)}
                        if group is not None: v = copy.deepcopy(on); v['Name'] = str(shape_name) if several else o['title']; add(v, fi); variants.append(v)
                        elif not several: add(base, fi)
                        else: single.append((chest_of(shape_name), legs_of(shape_name), fi, add))
                    if variants: switched.append(dict(group, Name=group.get('Name') or txt(NAMES[place]), Description=txt(SIZES[any(map(chest_of, var)), any(map(legs_of, var))][1]) if several else '', Options=[off] + variants, DefaultSettings=1))
                def menu(l, chest, legs):
                    """One choice per size, or per pair of sizes when a garment depends on both: Penumbra cannot pick a model from two menus."""
                    options = []
                    for c in dict.fromkeys(x[0] for x in l if x[0]) if chest else (None,):
                        for g in dict.fromkeys(x[1] for x in l if x[1]) if legs else (None,):
                            t = dict(Name=' / '.join(x for x in (c, g) if x), Description='', Files={}, FileSwaps={}, Manipulations=[]); options.append(t)
                            for q, r, *x in l:
                                if q in (None, c) and r in (None, g): x[1](t, x[0])
                    name, text = SIZES[chest, legs]; return dict(Version=0, Name=txt(name), Description=txt(text), Type='Single', Priority=100, DefaultSettings=0, Options=options)
                if any(c and g for c, g, *_ in single): groups.insert(0, menu(single, True, True))
                else: groups[:0] = [menu(l, c, not c) for c, l in ((True, [x for x in single if x[0]]), (False, [x for x in single if not x[0]])) if l]
                groups[:0] = switched
                for n in sorted(resources):
                    p, m = self.borrowed.get(n, (self, n))
                    with p.z.open(m) as a, z.open(n, 'w') as b:
                        while (d := a.read(1 << 20)): b.write(d)
                put = lambda n, x: z.writestr(n, json.dumps(x, ensure_ascii=False, indent=2))
                put('meta.json', dict(FileVersion=3, Name=f'{self.title} ({body}){name_suffix}', Author=self.meta.get('Author') or '', Description=txt('Converted to {body} with Crossweave {version}. For private use.', body=body, version=version) + '\n' + details, Version=version, Website=self.meta.get('Website') or '', ModTags=[]))
                base.setdefault('Version', 0); [base.pop(k, None) for k in ('Name', 'Description')]; put('default_mod.json', base)
                for i, g in enumerate(groups, 1): g.setdefault('Version', 0); g.setdefault('Priority', 0); g.setdefault('DefaultSettings', 0); put(f'group_{i:03}_{re.sub(r"[^a-z0-9]+", "_", (g.get("Name") or "g").lower())[:40]}.json', g)
            if os.name != 'nt': os.chmod(tmp, 0o644)
            try: os.link(tmp, dest)       # fails if the file appeared in the meantime: nothing is ever overwritten
            except FileExistsError: raise
            except OSError:               # drive without links (USB stick, network share)
                with open(dest, 'xb') as b, open(tmp, 'rb') as a: shutil.copyfileobj(a, b)
        finally: os.unlink(tmp)
        return dest
