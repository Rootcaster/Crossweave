<p align="center"><img src="crossweave/crossweave.svg" width="96" alt=""></p>

# Crossweave

[English](README.md) · [Français](README.fr.md) · **Deutsch**

[Website](https://rootcaster.github.io/Crossweave/) · [Herunterladen](https://github.com/Rootcaster/Crossweave/releases)

Crossweave verwandelt Final-Fantasy-XIV-Outfits **für Männer (TBSE) in Outfits für Frauen**: Tre+, Bibo+, YAB+, Rue+ oder LavaBod+. Es liest ein Penumbra-Paket (`.pmp`), passt die Kleidung an den gewählten Körper an und erstellt ein neues Paket. Blender oder 3D-Kenntnisse brauchst du nicht.

> [!WARNING]
> **Noch in Entwicklung, mit vielen Fehlern.** Sieh dir das Ergebnis in Bewegung an, bevor du es benutzt.
>
> Wenn sich ein Outfit nicht oder schlecht umwandeln lässt, [schick mir den Link zum Mod](https://github.com/Rootcaster/Crossweave/issues/new?template=mod.yml). Bitte den Link zur Mod-Seite, nicht die Datei.

![Die Liste der Körper](images/bodies-de.png)

## Was du brauchst

- Final Fantasy XIV und [Penumbra](https://github.com/xivdev/Penumbra).
- **TBSE** und **mindestens einen** der weiblichen Körper: Tre+, Bibo+, YAB+, Rue+ oder LavaBod+. Installiere sie in Penumbra oder füge ihre Datei in Crossweave hinzu.

Crossweave enthält keinen Körper, keinen Mod und keine Spieldatei. Die Seite **Körper** zeigt, was bereit ist, und öffnet die Seite des jeweiligen Autors. Weitere Körper folgen nach und nach.

## Installation

Lade die neueste Version von der [Release-Seite](https://github.com/Rootcaster/Crossweave/releases) herunter:

| System | Datei |
|---|---|
| Windows | `Crossweave.exe` |
| Linux | `Crossweave-x86_64.AppImage` oder `Crossweave.flatpak` |

Das Windows-Programm ist nicht signiert, daher kann SmartScreen eine Warnung anzeigen.

<details>
<summary>Aus dem Quellcode oder über die Befehlszeile starten</summary>

Python 3.12 oder neuer:

```bash
pip install -r requirements.txt
python -m crossweave
```

Ohne Fenster:

```bash
python -m crossweave --prepare --mods "path/to/penumbra mods" --game "path/to/FINAL FANTASY XIV"
python -m crossweave --list-bodies
python -m crossweave --convert outfit.pmp --body "Rue+" --chest "Small,Medium,Large" --legs "Watermelon Crushers - A,Skull Crushers - A" --output "outfit Rue.pmp"
```

</details>

## Ein Outfit umwandeln

1. **Erster Start.** Prüfe die beiden gefundenen Ordner (Penumbra-Mods und das Spiel) und lass dann die Körper einlesen.
2. **Öffne einen Mod.** Wähle ihn in der Bibliothek oder ziehe eine `.pmp`-, `.ttmp2`- oder `.zip`-Datei ins Fenster. Ein in Penumbra installierter Mod geht auch: Klicke auf **In Penumbra installierte Mods** oder zieh seinen Ordner hinein. Er wird nur gelesen. Die empfohlene Auswahl ist schon getroffen.
3. **Wähle den neuen Körper** und eine oder mehrere Größen für Brust und Beine. Ein Kleid oder ein langer Mantel hängt von beidem ab: Penumbra zeigt dann ein einziges Menü mit den Kombinationen, und die Umwandlung dauert länger.
4. **Umwandeln.** Links ist das Original, rechts das Ergebnis.
5. **Exportiere das Paket** und importiere es in Penumbra. Der neue Körper muss dort ebenfalls aktiv sein, mit derselben Brust und denselben Beinen wie das Outfit.

## Das Outfit anpassen

**Mod-Optionen**, links: Aktiviere oder deaktiviere die Optionen, die der Autor eingebaut hat. Das ändert nur die Vorschau; in Penumbra bleiben alle verfügbar.

**Werkstatt**, rechts: Klicke auf ein Teil des Outfits oder wähle es in der Liste und nimm dann eines der 28 Werkzeuge. Sie sind in vier Gruppen sortiert (Transformieren, Schnitt, Modellieren, Passform und Lagen), dazu gibt es ein Suchfeld. Sieh dir die Vorschau an und übernimm sie. Alles lässt sich rückgängig machen, und deine Anpassungen gelten für alle gewählten Brustgrößen, außer du setzt das Häkchen „Nur …“ für die angezeigte.

## So funktioniert es

1. TBSE wird Knochen für Knochen auf den neuen Körper gesetzt, dann wird seine Haut an die neue angepasst.
2. Eine flache Brust weiß nicht, wohin sie auf einer Frauenbrust gehört. Deshalb bekommt der neue Körper zuerst eine flache Brust auf seinem eigenen Netz; TBSE wird damit abgeglichen; danach kehrt jeder Punkt an seinen echten Platz zurück.
3. Das Relief der männlichen Muskeln im engen Stoff wird geglättet.
4. Die Lagen werden wieder geordnet, von der Haut nach außen.
5. Das neue Paket benutzt die Haut des neuen Körpers. Dasselbe Modell gilt für alle weiblichen Völker außer Lalafell.

Der ursprüngliche Mod wird nie verändert und ein vorhandenes Paket nie überschrieben. Alles läuft auf deinem Computer. Keine deiner Dateien verlässt ihn. Einmal am Tag fragt Crossweave bei GitHub nach, ob es eine neue Version gibt: Das lässt sich in den Einstellungen abschalten. Das Flatpak hat keinen Internetzugang und fragt deshalb nie nach.

## Grenzen

- Körper, die TBSE ähneln, etwa TBSE-X, können funktionieren, aber weniger genau. Modelle nur für Hochländer werden nicht gelesen.
- Hüte und Ohrringe werden nicht umgewandelt.
- Outfits mit vielen Lagen brauchen eventuell Korrekturen, besonders bei großer Brust.
- Hände für Tre+ haben immer die kurzen Nägel.
- Die Vorschau kann einige Animationen des Spiels abspielen, lange Stoffe schwingen dort aber nicht mit. Prüfe das Ergebnis auch im Spiel.

## Respekt für die Autoren

Ein umgewandeltes Outfit bleibt das Werk seines Autors. Behalte es für dich, außer der Autor erlaubt das Teilen. Dasselbe gilt für die Körper: Lade sie von den Seiten ihrer Autoren herunter.

## Transparenz

Crossweave entsteht durch Vibe Coding, mit Claude und Codex.

## Lizenz

[MIT](LICENSE), © 2026 RootCaster. Die Pakete enthalten Python, NumPy, PyOpenGL, Pillow und Qt for Python (LGPL), jeweils unter eigener Lizenz.

Fanprojekt, ohne Verbindung zu Square Enix, Penumbra oder den Autoren der Körper. FINAL FANTASY XIV © SQUARE ENIX.
