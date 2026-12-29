<p align="center"><img src="crossweave/crossweave.svg" width="96" alt=""></p>

# Crossweave

[English](README.md) · **Français** · [Deutsch](README.de.md)

[Site](https://rootcaster.github.io/Crossweave/) · [Télécharger](https://github.com/Rootcaster/Crossweave/releases)

Crossweave transforme les tenues Final Fantasy XIV **pour hommes (TBSE) en tenues pour femmes** : Tre+, Bibo+, YAB+, Rue+ ou LavaBod+. Il lit un pack Penumbra (`.pmp`), ajuste les vêtements au corps que tu choisis et crée un nouveau pack. Pas besoin de Blender ni de connaissances en 3D.

> [!WARNING]
> **Encore en développement, avec beaucoup de bugs.** Regarde le résultat en mouvement avant de l’utiliser.
>
> Si une tenue ne se convertit pas, ou se convertit mal, [envoie-moi le lien du mod](https://github.com/Rootcaster/Crossweave/issues/new?template=mod.yml). Donne le lien de la page du mod, pas son fichier.

![La liste des corps](images/bodies-fr.png)

## Ce qu’il te faut

- Final Fantasy XIV et [Penumbra](https://github.com/xivdev/Penumbra).
- **TBSE** et **au moins un** des corps féminins : Tre+, Bibo+, YAB+, Rue+ ou LavaBod+. Installe-les dans Penumbra, ou ajoute leur fichier dans Crossweave.

Crossweave ne contient aucun corps, aucun mod et aucun fichier du jeu. La page **Corps** montre ce qui est prêt et ouvre la page de chaque auteur. Les autres corps viendront petit à petit.

## Installation

Télécharge la dernière version sur la [page des versions](https://github.com/Rootcaster/Crossweave/releases) :

| Système | Fichier |
|---|---|
| Windows | `Crossweave.exe` |
| Linux | `Crossweave-x86_64.AppImage` ou `Crossweave.flatpak` |

Le programme Windows n’est pas signé : SmartScreen peut afficher un avertissement.

<details>
<summary>Lancer depuis le code source, ou en ligne de commande</summary>

Python 3.12 ou plus récent :

```bash
pip install -r requirements.txt
python -m crossweave
```

Sans fenêtre :

```bash
python -m crossweave --prepare --mods "path/to/penumbra mods" --game "path/to/FINAL FANTASY XIV"
python -m crossweave --list-bodies
python -m crossweave --convert outfit.pmp --body "Rue+" --chest "Small,Medium,Large" --legs "Watermelon Crushers - A,Skull Crushers - A" --output "outfit Rue.pmp"
```

</details>

## Convertir une tenue

1. **Premier lancement.** Vérifie les deux dossiers trouvés par Crossweave (les mods de Penumbra et le jeu), puis clique sur **Lire les corps**.
2. **Ouvre un mod.** Choisis-le dans la bibliothèque, clique sur **Ouvrir un mod**, ou dépose un fichier `.pmp`, `.ttmp2` ou `.zip` dans la fenêtre. Un mod installé dans Penumbra convient aussi : clique sur **Mods installés dans Penumbra** ou dépose son dossier. Il est seulement lu. Clique ensuite sur **Préparer la conversion**. Les choix conseillés sont déjà faits.
3. **Choisis le nouveau corps** et coche une ou plusieurs tailles de poitrine et de jambes. Une robe ou un long manteau dépend des deux : Penumbra affiche alors un seul menu avec les combinaisons, et la conversion prend plus de temps.
4. **Convertis.** L’original est à gauche, le résultat à droite.
5. **Exporte le pack** et importe-le dans Penumbra. Le nouveau corps doit y être activé aussi, avec la même poitrine et les mêmes jambes que la tenue.

## Retoucher la tenue

**Options du mod**, à gauche : coche ou décoche les options prévues par l’auteur. Cela ne change que l’aperçu ; elles restent toutes disponibles dans Penumbra.

**Atelier**, à droite : clique sur une pièce de la tenue ou choisis-la dans la liste, puis prends un des 28 outils. Ils sont rangés en quatre groupes (Transformer, Coupe, Sculpter, Ajustement et couches), avec un champ de recherche. Regarde l’aperçu, puis applique-le. Tout peut être annulé, et tes retouches valent pour toutes les tailles de poitrine choisies, sauf si tu coches « … seulement » pour celle qui est affichée.

## Comment ça marche

1. TBSE est posé sur le nouveau corps os par os, puis sa peau est ajustée à la nouvelle.
2. Une poitrine plate ne sait pas où aller sur un sein. Le nouveau corps reçoit donc d’abord une poitrine plate, sur son propre maillage ; TBSE est comparé à elle ; puis chaque point retourne à sa vraie place sur le sein.
3. Le relief des muscles masculins moulé dans le tissu serré est lissé.
4. Les couches sont remises dans l’ordre, de la peau vers l’extérieur.
5. Le nouveau pack utilise la peau du nouveau corps. Le même modèle sert à toutes les races féminines, sauf les Lalafelles.

Le mod d’origine n’est jamais modifié et un pack existant n’est jamais remplacé. Tout se passe sur ton ordinateur. Aucun de tes fichiers n’en sort. Une fois par jour, Crossweave demande à GitHub s’il existe une nouvelle version : tu peux le désactiver dans les réglages. Le Flatpak n’a pas accès à internet, il ne le demande donc jamais.

## Limites

- Les corps proches de TBSE, comme TBSE-X, peuvent marcher, avec moins de précision. Les modèles faits seulement pour les Hyurgoths ne sont pas lus.
- Les chapeaux et les boucles d’oreilles ne sont pas convertis.
- Les tenues à plusieurs couches peuvent demander des corrections, surtout sur une forte poitrine.
- Les mains converties vers Tre+ ont toujours les ongles courts.
- L’aperçu peut jouer des animations du jeu, mais les tissus longs n’y balancent pas. Vérifie aussi le résultat en jeu.

## Respecte les auteurs

Une tenue convertie reste l’œuvre de son auteur. Garde-la pour toi, sauf si l’auteur autorise le partage. C’est pareil pour les corps : télécharge-les sur la page de leur auteur.

## Transparence

Crossweave est fait en vibe coding, avec Claude et Codex.

## Licence

[MIT](LICENSE), © 2026 RootCaster. Les paquets contiennent Python, NumPy, PyOpenGL, Pillow et Qt for Python (LGPL), chacun sous sa propre licence.

Projet de fan, sans lien avec Square Enix, Penumbra ou les auteurs des corps. FINAL FANTASY XIV © SQUARE ENIX.
