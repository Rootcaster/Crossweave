"""python -m crossweave [file.pmp] | --convert in.pmp --output out.pmp | --prepare | --self-test"""
import argparse, os, sys
from pathlib import Path


def _arguments():
    p = argparse.ArgumentParser(prog='crossweave', description='Fits FFXIV outfits made for one female body onto another (all races but Lalafell).')
    p.add_argument('file', nargs='?', help='mod to open (.pmp or .zip)')
    p.add_argument('--convert', metavar='PMP', help='convert without opening the window'); p.add_argument('--output', metavar='PMP', help='new pack to create (never overwrites)')
    p.add_argument('--body', help='new body, for example Rue+'); p.add_argument('--chest', help='chest sizes, comma separated'); p.add_argument('--legs', help='sizes of the legs, comma separated'); p.add_argument('--hands'); p.add_argument('--feet'); p.add_argument('--list-bodies', action='store_true', help='show the installed bodies and their sizes'); p.add_argument('--add-body', metavar='PMP', help='read a body that is not installed'); p.add_argument('--parts', help='only these parts: top,dwn,glv,sho')
    p.add_argument('--member', help='pack to read inside a .zip that contains several')
    p.add_argument('--prepare', action='store_true', help='read the installed bodies'); p.add_argument('--mods', help='Penumbra mod folder'); p.add_argument('--game', help='game folder')
    p.add_argument('--lang', choices=('en', 'fr', 'de')); p.add_argument('--try-display', type=int, help=argparse.SUPPRESS); p.add_argument('--self-test', action='store_true', help='check that the program is complete'); p.add_argument('--log', help='write messages to this file')
    return p.parse_args()


def main():
    for v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS'): os.environ.setdefault(v, '4')       # leave room for the computer (the game may be running)
    if getattr(sys, 'frozen', False) and sys.platform.startswith('linux'):                       # programs started from here must use the system libraries
        v = os.environ.pop('LD_LIBRARY_PATH_ORIG', None); os.environ.pop('LD_LIBRARY_PATH', None)
        if v: os.environ['LD_LIBRARY_PATH'] = v
    for n in ('stdout', 'stderr'):                                                              # Windows program without a console
        f = getattr(sys, n)
        if f is None: setattr(sys, n, open(os.devnull, 'w', encoding='utf-8'))
        elif hasattr(f, 'reconfigure'): f.reconfigure(encoding='utf-8', errors='replace')
    a = _arguments()
    if a.log: sys.stdout = sys.stderr = open(a.log, 'w', encoding='utf-8', buffering=1)
    if a.log: import faulthandler; faulthandler.enable(sys.stderr)                               # leave a trace after a hard crash
    if a.try_display: from crossweave import gl_linux; return gl_linux.try_display(a.try_display)
    if hasattr(os, 'nice'): os.nice(5)
    from crossweave import config, language
    language.choose(a.lang or config.read_data().get('language') or language.system_language())
    if a.self_test:
        from crossweave import gl_linux; from crossweave.self_check import self_check
        gl_linux.choose(); return self_check()
    if a.prepare or a.convert or a.list_bodies or a.add_body:
        from crossweave import bodies
        try:
            if a.add_body: print(bodies.add_body(a.add_body))       # first: it may be the body that was missing
            if a.prepare or not bodies.ready():
                m, j = config.guess_folders(); m, j = a.mods or m, a.game or j; print(m, '|', j); bodies.run_setup(m, j, print); config.write_data(mods=m, game_dir=j)
            if a.list_bodies:
                c = bodies.Catalogue()
                for f in c.families(): print(f, *(f'   {p}: ' + ', '.join(e['title'] for e in c.targets(p, f)) for p in bodies.PLACES), sep='\n')
            if a.convert:
                if not a.output: raise ValueError('--output ?')
                from crossweave.project import Pack, Project, goal_for
                P = Pack(a.convert, a.member); goal = goal_for(a.body or bodies.Catalogue().families()[0], a.chest and [x.strip() for x in a.chest.split(',')], a.legs and [x.strip() for x in a.legs.split(',')], a.hands, a.feet); ch = {k: P.suggest(k) for k in P.options if not a.parts or k in a.parts.split(',')}
                p = Project(a.convert, ch, goal, print, P.internal).convert_all()
                print(*p.auto, sep='\n')
                print(p.export_pack(a.output))
        except (ValueError, OSError) as e: print(e, file=sys.stderr); return 1
        return 0
    if a.lang: config.remember(language=a.lang)
    from crossweave import gl_linux
    if not gl_linux.choose(): return gl_linux.explain(a.lang)
    from crossweave.interface import main as open_project
    return open_project(a.file, a.lang)


if __name__ == '__main__': sys.exit(main())
