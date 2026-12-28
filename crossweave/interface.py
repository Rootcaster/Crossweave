"""Crossweave window: what is particular to this program. The rest is in window.py, from_mod.py and to_bodies.py."""
from .window import *
from .from_mod import *
from .to_bodies import *
from .by_size import *


class MainWindow(BySize, ToBodies, FromMod, Window):
    def fill_goal(self): families = bodies.Catalogue().families(); self.c_family.clear(); [self.c_family.addItem(f, f) for f in families]; k = config.read_data().get('target_family'); self.show_target(k if k in families else families[0])
    def show_bases(self): self.l_base = label('', 'ok'); self.g_choices.addWidget(self.l_base); [c.currentIndexChanged.connect(lambda _: self.show_base()) for c in self.combos.values()]; self.show_base()
    def show_base(self):
        """Body for which the chosen variants were made, measured on their own skin."""
        if not hasattr(self.pack, 'bases'): self.pack.bases = {}; self.cat = bodies.Catalogue()
        found = []
        for pl, c in self.combos.items():
            i = c.currentData()
            if i is None or i < 0 or pl not in PLACES: continue
            if (pl, i) not in self.pack.bases:
                try: s = bodies.read_skin(self.pack.raw_model(self.pack.options[pl][i])); e, d = self.cat.choose(pl, s, self.pack.region_of(), self.pack.options[pl][i]['title']) if s and len(s['P']) > 60 else (None, None); self.pack.bases[pl, i] = None if d is None else txt('unknown body, read from the outfit') if d > .0002 and s['layout'] == e['layout'] else self.cat.title(e)
                except Exception: self.pack.bases[pl, i] = None
            if self.pack.bases[pl, i]: found.append(f'{txt(NAMES[pl])} : <b>{escape(self.pack.bases[pl, i])}</b>')
        self.l_base.setText(txt('Base recognised') + '<br>' + '<br>'.join(found) if found else txt('This outfit shows no skin: its base is guessed from its name.'))


def main(file_path=None, lang=None): return run(MainWindow, file_path, lang)
