"""The bodies known to the program: how to recognise them by their name and where their page is. No body is shipped or downloaded: this is only a list.
One male body to start from, several female bodies to arrive at: one of them is enough. To add another one: a line here, then real outfits tried on it."""
import re
HELIO = 'https://heliosphere.app/mod/'
FREE, ACCOUNT, NOWHERE = 'free', 'account', 'nowhere'; TEXT = 'Also contains: {names}'       # FREE: direct download without an account. ACCOUNT: the site may ask to sign in
SOURCE, TARGET = 'Male body to start from', 'Female body to arrive at'
# name, pattern (on the name in lower case, + and _ replaced by a space), role, page, access, remark, names for the remark
KNOWN = (
    ('TBSE', r'(\btbse\b|\bbody se\b)(?! ?-? ?[xzqhf]\b)', SOURCE, HELIO + '00e1decfyd2aqbhb7x20b9ccbm', FREE),
    ('Tre+', r'\btre\b', TARGET, HELIO + 'ftaxs2xnvh7d75v2yvwf0tmsb4', FREE),
    ('Bibo+', r'\bbibo\b', TARGET, HELIO + 'bibo', FREE),
    ('YAB+', r'yet another body|\byab\b', TARGET, HELIO + 'yab', FREE),
    ('Rue+', r'\brue\b', TARGET, HELIO + 'rue', FREE),
    ('LavaBod+', r'lava ?bod|\blava\b|\bla ?rue\b|lavarue', TARGET, HELIO + 'awv0qv39ch0gzavbxxj3js4mb8', FREE, TEXT, 'LaRue, Omoi, Teardrop, Cupcake, Sugar'))
# bodies derived from these ones: they carry the name of their base, but have another shape or other bones
DERIVED = re.compile(r'\byas\b|\bnymph\b|\byara\b|\bvanilla\b|\bplush\b|\bkniku\b|\buranus\b|\bjupiter|\bbacchante\b|\bpythia\b|\bcompat|\brue ?- ?b\b|yet another (?!body)|\bsagii|\bdewdrop\b|\bgaia\b|soft tummy')
FIRST = ('LavaBod+',)       # its packs often name YAB+ or Rue+ too: tried before them
RACE = {SOURCE: '0101', TARGET: '0201'}       # common model of the men, common model of the women
_by_name = {k[0]: (re.compile(k[1]), RACE[k[2]]) for k in KNOWN}; _order = [*FIRST, *(k[0] for k in KNOWN if k[0] not in FIRST)]
SOURCES, TARGETS = ([k[0] for k in KNOWN if k[2] == r] for r in (SOURCE, TARGET))


def family_of(name):
    """Which known body a mod is, from its name, or None."""
    n = name.lower().replace('+', ' ').replace('_', ' '); f = next((f for f in _order if _by_name[f][0].search(n)), None); return None if f in TARGETS and DERIVED.search(n) else f
def race_of(family): return _by_name[family][1]
def is_target(family): return race_of(family) == RACE[TARGET]


def table(ready):
    """Rows for the list: (group, name, state, page, access, remark, names). `ready`: families already read on this computer."""
    return [(k[2], k[0], 'ready' if k[0] in ready else 'available', k[3], k[4], *(*k[5:], '', '')[:2]) for k in KNOWN]
