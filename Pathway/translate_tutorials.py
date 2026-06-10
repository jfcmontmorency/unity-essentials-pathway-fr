#!/usr/bin/env python3
"""
Translate Unity tutorial .asset files to French.

Rules:
- Translate all UI text (titles, paragraphs, button labels)
- Keep Unity Editor UI names in English (Scene view, Hierarchy, Inspector, etc.)
- Translate navigation buttons (Next → Suivant, Done → Terminé)
- Preserve all HTML tags, escape sequences, and YAML structure
"""
import os
import re
import sys

TUTORIALS_DIR = "Assets/_Unity Essentials/Tutorials"

# ─── Translation Dictionary ──────────────────────────────────────────────────
# Keys are exact strings as they appear in m_Untranslated fields (after unwrapping YAML)
# Values are French translations
TRANSLATIONS = {
    # ── Buttons ──
    "Next": "Suivant",
    "Done": "Terminé",
    "Close": "Fermer",
    "Start Mission 1": "Démarrer la Mission 1",
    "Continue to the next Mission": "Continuer vers la prochaine Mission",
    "Proceed to the next tutorial": "Passer au tutoriel suivant",
    "Instructions": "Instructions",
    "Overview": "Aperçu",
    "Page title": "Titre de la page",

    # ── Welcome page ──
    "Unity Essentials Guided Project": "Projet guidé Unity Essentials",
    "Welcome to the Unity Essentials in-Editor Pathway!": "Bienvenue dans le Parcours Unity Essentials dans l'Éditeur !",
    "UNITY ESSENTIALS": "UNITY ESSENTIALS",
    "Master the basics of creating with Unity": "Maîtrise les bases de la création avec Unity",

    # ── Module titles ──
    "1 |  Editor Essentials": "1 |  Essentiels de l'Éditeur",
    "2 |  3D Essentials": "2 |  Essentiels 3D",
    "3 |  Audio Essentials": "3 |  Essentiels Audio",
    "4 |  Programming Essentials": "4 |  Essentiels de Programmation",
    "5 |  2D Essentials": "5 |  Essentiels 2D",
    "6 |  Publishing Essentials": "6 |  Essentiels de Publication",

    # ── Module 1 – Editor Essentials ──
    "Explore a playground scene and design a mural to get comfortable with the Unity interface.": "Explore une scène de terrain de jeu et conçois une fresque pour te familiariser avec l'interface Unity.",
    "1 - Explore the Editor interface": "1 - Explorer l'interface de l'Éditeur",
    "Jump into your first Unity scene and familiarize yourself with the layout of the Unity Editor.": "Plonge dans ta première scène Unity et familiarise-toi avec la disposition de l'Éditeur Unity.",
    "2 - Master 3D scene navigation": "2 - Maîtriser la navigation en scène 3D",
    "4 - Design a mural in the Scene view": "4 - Concevoir une fresque dans la Scene view",
    "Use the move and rotate tools in the <b>Scene</b> view to create a mural.": "Utilise les outils de déplacement et de rotation dans la <b>Scene</b> view pour créer une fresque.",
    "Mission overview": "Aperçu de la mission",
    "Tutorial overview": "Aperçu du tutoriel",
    "Open the playground scene": "Ouvrir la scène de terrain de jeu",
    "To get started, you'll first need to open the <b>Playground</b> scene.": "Pour commencer, tu dois d'abord ouvrir la scène <b>Playground</b>.",
    "Open a scene from the Project window": "Ouvrir une scène depuis la Project window",
    "Move around 3D space in the Scene view": "Se déplacer dans l'espace 3D dans la Scene view",
    "Use the Pan tool": "Utiliser l'outil Pan",
    "Enter Play mode in Game view": "Entrer en mode Play dans la Game view",
    "Save your scene": "Sauvegarder ta scène",
    "Get a top view of the mural": "Obtenir une vue de dessus de la fresque",
    "Select the Move tool with global coordinates": "Sélectionner l'outil Move avec les coordonnées globales",
    "Move the first large piece": "Déplacer la première grande pièce",
    "Rotate the first piece": "Faire pivoter la première pièce",
    "Move the next piece with shortcuts": "Déplacer la pièce suivante avec des raccourcis",
    "Move the next piece on a plane in isometric view": "Déplacer la pièce suivante sur un plan en vue isométrique",
    "Complete your mural": "Compléter ta fresque",
    "Hide the reference image": "Masquer l'image de référence",
    "Design a mural in the Scene view": "Concevoir une fresque dans la Scene view",
    "Move to the start of the rings course": "Se déplacer au début du parcours des anneaux",
    "Frame, Orbit, Zoom through the rings course": "Cadrer, Orbiter, Zoomer à travers le parcours des anneaux",
    "Fly through the rings course": "Voler à travers le parcours des anneaux",
    "Hide the rings": "Masquer les anneaux",
    "Pass the Scene view flying test": "Réussir le test de vol dans la Scene view",
    "Use the Scene view gizmos to reveal the final hidden number": "Utiliser les gizmos de la Scene view pour révéler le dernier nombre caché",
    "Enter the correct code in Play mode": "Entrer le code correct en mode Play",
    "Frame the four playground areas": "Cadrer les quatre zones du terrain de jeu",
    "Use Flythrough mode in the Scene view": "Utiliser le mode Flythrough dans la Scene view",
    "Open the Keyboard shortcut reference sheet": "Ouvrir la feuille de référence des raccourcis clavier",
    "Enter Play mode and enter an incorrect code": "Entrer en mode Play et saisir un code incorrect",
    "Use Flythrough mode to find the number on the swingset": "Utiliser le mode Flythrough pour trouver le nombre sur la balançoire",
    "Frame and zoom to find the second number inside the grill": "Cadrer et zoomer pour trouver le deuxième nombre à l'intérieur du gril",
    "Orbit around the play structure to find the third number": "Orbiter autour de la structure de jeu pour trouver le troisième nombre",
    "Master 3D scene navigation": "Maîtriser la navigation en scène 3D",
    "Explore the scene contents with the Hierarchy window": "Explorer le contenu de la scène avec la Hierarchy window",
    "\"Edit the GameObjects\\u2019 properties in the Inspector\"": "\"Modifier les propriétés des GameObjects dans l'Inspector\"",
    "Proceed to the next tutorial where you'll explore a playground scene and collect codes.": "Passe au tutoriel suivant où tu exploreras une scène de terrain de jeu et collecteras des codes.",
    "Explore the Editor interface": "Explorer l'interface de l'Éditeur",
    "Proceed to the next tutorial to fly through rings around the playground.": "Passe au tutoriel suivant pour voler à travers les anneaux autour du terrain de jeu.",
    "Proceed to the next tutorial, where you\\u2019ll learn to use the Move and Rotate tools.": "Passe au tutoriel suivant, où tu apprendras à utiliser les outils Move et Rotate.",
    "Review and proceed to the next tutorial": "Réviser et passer au tutoriel suivant",
    "Proceed to the next tutorial where you'll complete your 2D Puzzle Game.": "Passe au tutoriel suivant où tu complèteras ton jeu de puzzle 2D.",
    "3 - Pass the <b>Scene</b> view flying test": "3 - Réussir le test de vol dans la <b>Scene</b> view",

    # ── Module 1 – More things to try ──
    "5 - Editor Essentials: More things to try": "5 - Essentiels de l'Éditeur : Pour aller plus loin",
    "'Editor Essentials: More things to try'": "'Essentiels de l'Éditeur : Pour aller plus loin'",
    "Editor Essentials: More things to try": "Essentiels de l'Éditeur : Pour aller plus loin",
    "Easy: Complete the rings flythrough using Q and E": "Facile : Terminer le parcours des anneaux avec Q et E",
    "Medium: Make another mural": "Moyen : Réaliser une autre fresque",
    "Expert: Put together the tube slide": "Expert : Assembler le toboggan tubulaire",

    # ── Module 2 – 3D Essentials ──
    "1 - Add furniture to the kid's room": "1 - Ajouter du mobilier dans la chambre d'enfant",
    "Open the bedroom scene and furnish it with various items to fill out the space.": "Ouvre la scène de la chambre et meuble-la avec divers objets pour remplir l'espace.",
    "2 - Make a bouncy ball": "2 - Créer une balle rebondissante",
    "3 - Make a tower of prefab blocks": "3 - Construire une tour de blocs prefab",
    "Use new primitive shapes to build a balanced structure while learning about prefabs.": "Utilise de nouvelles formes primitives pour construire une structure équilibrée en apprenant les prefabs.",
    "4 - Adjust the lights, background, and camera angle": "4 - Ajuster les lumières, l'arrière-plan et l'angle de caméra",
    "Edit the lighting, change the background, and position your camera to capture the perfect shot.": "Modifie l'éclairage, change l'arrière-plan et positionne ta caméra pour capturer la vue parfaite.",
    "5 - 3D Essentials: More things to try": "5 - Essentiels 3D : Pour aller plus loin",
    "Share your work with others completing the pathway and see what they've built!": "Partage ton travail avec d'autres personnes qui suivent le parcours et vois ce qu'elles ont construit !",
    "Open the 3D Scene": "Ouvrir la scène 3D",
    "Drag the bedroom prefab into the scene": "Glisser le prefab de la chambre dans la scène",
    "Position the bedroom at the origin": "Positionner la chambre à l'origine",
    "Add a bed to the bedroom": "Ajouter un lit dans la chambre",
    "Decorate with more furniture": "Décorer avec plus de mobilier",
    "Add furniture to the kid's room": "Ajouter du mobilier dans la chambre d'enfant",
    "Adjust your camera": "Ajuster ta caméra",
    "Align the camera with the perfect view": "Aligner la caméra sur la vue parfaite",
    "Adjust your lighting": "Ajuster ton éclairage",
    "Edit the skybox": "Modifier le skybox",
    "Edit Playmode Tint": "Modifier la teinte du mode Play",
    "Adjust the lights, background, and camera angle": "Ajuster les lumières, l'arrière-plan et l'angle de caméra",
    "Turn the block tower into a prefab": "Transformer la tour de blocs en prefab",
    "Adjust the ball's mass": "Ajuster la masse de la balle",
    "Add a block and reset its Transform": "Ajouter un bloc et réinitialiser son Transform",
    "Reposition and scale the block": "Repositionner et redimensionner le bloc",
    "Add Rigidbody Component": "Ajouter le composant Rigidbody",
    "Create a Block Prefab": "Créer un prefab de bloc",
    "Create a tower from prefab blocks": "Construire une tour avec des blocs prefab",
    "Reduce the weight in prefab editing mode": "Réduire le poids en mode édition de prefab",
    "Add a material to the prefab": "Ajouter un matériau au prefab",
    "Organize blocks with a parent GameObject": "Organiser les blocs avec un GameObject parent",
    "Make a tower of prefab blocks": "Construire une tour de blocs prefab",
    "Add a ramp and test collision": "Ajouter une rampe et tester la collision",
    "Add a Collider to the ramp": "Ajouter un Collider à la rampe",
    "Create and rename a sphere": "Créer et renommer une sphère",
    "Edit the sphere's scale": "Modifier l'échelle de la sphère",
    "Position the ball in the air": "Positionner la balle dans les airs",
    "Create and apply a new material": "Créer et appliquer un nouveau matériau",
    "Adjust the material properties": "Ajuster les propriétés du matériau",
    "Add a Rigidbody and test": "Ajouter un Rigidbody et tester",
    "Create and apply a Physics Material": "Créer et appliquer un matériau physique",
    "Review the components": "Revoir les composants",
    "Make a bouncy ball": "Créer une balle rebondissante",
    "Easy: Make a perfect block tower with vertex snapping": "Facile : Créer une tour de blocs parfaite avec l'accrochage aux sommets",
    "Medium: Add different shaped prefab blocks": "Moyen : Ajouter des blocs prefab de formes différentes",
    "Expert: Add and frame custom artwork": "Expert : Ajouter et cadrer des œuvres personnalisées",
    "3D Essentials: More things to try": "Essentiels 3D : Pour aller plus loin",
    "Proceed to the next tutorial where you'll make a ball bounce around the room.": "Passe au tutoriel suivant où tu feras rebondir une balle dans la pièce.",
    "Proceed to the next tutorial where you'll add a tower of falling blocks.": "Passe au tutoriel suivant où tu ajouteras une tour de blocs qui tombent.",
    "Proceed to the next tutorial where you'll edit the lighting, skybox, and camera for your room.": "Passe au tutoriel suivant où tu modifieras l'éclairage, le skybox et la caméra de ta pièce.",

    # ── Module 3 – Audio Essentials ──
    "3 |  Audio Essentials": "3 |  Essentiels Audio",
    "Implement spatial 3D audio in a kitchen scene that immerses the player in the environment.": "Implémente de l'audio 3D spatial dans une scène de cuisine pour plonger le joueur dans l'environnement.",
    "1 - Create an immersive soundscape": "1 - Créer un paysage sonore immersif",
    "Bring a kitchen scene to life with audio, including some background music and spatial sound effects.": "Donne vie à une scène de cuisine avec de l'audio, incluant de la musique de fond et des effets sonores spatiaux.",
    "2 - Audio Essentials: More things to try": "2 - Essentiels Audio : Pour aller plus loin",
    "Further develop your project and skills with optional challenges related to audio in Unity.": "Développe davantage ton projet et tes compétences avec des défis facultatifs liés à l'audio dans Unity.",
    "Create an immersive soundscape": "Créer un paysage sonore immersif",
    "Open the kitchen scene and enter Play mode": "Ouvrir la scène de cuisine et entrer en mode Play",
    "Add a pot to the stove": "Ajouter une casserole sur la cuisinière",
    "Add a boiling sound": "Ajouter un son d'ébullition",
    "Make it a 3D Audio Source": "En faire une Source Audio 3D",
    "Add background music": "Ajouter de la musique de fond",
    "Add random bird sounds outside": "Ajouter des sons d'oiseaux aléatoires à l'extérieur",
    "Audio Essentials: More things to try": "Essentiels Audio : Pour aller plus loin",
    "Easy: Add a humming sound coming from the refrigerator": "Facile : Ajouter un bourdonnement provenant du réfrigérateur",
    "Medium: Source some new background music": "Moyen : Trouver une nouvelle musique de fond",
    "Expert: Experiment with reverb zones": "Expert : Expérimenter avec les zones de réverbération",
    "Proceed to the next tutorial, which includes optional challenges for audio.": "Passe au tutoriel suivant, qui comprend des défis facultatifs pour l'audio.",
    "Instruction": "Instruction",

    # ── Module 4 – Programming Essentials ──
    "4 |  Programming Essentials": "4 |  Essentiels de Programmation",
    "Learn the basics of C# to program an experience where the player moves around a living room and collects items.": "Apprends les bases du C# pour programmer une expérience où le joueur se déplace dans un salon et collecte des objets.",
    "1 - Add a movement script": "1 - Ajouter un script de mouvement",
    "Select the player character and create your first script that gives the player control.": "Sélectionne le personnage joueur et crée ton premier script qui donne le contrôle au joueur.",
    "2 - Create a rotating collectible": "2 - Créer un collectible rotatif",
    "Program your first line of code from scratch to make your collectible rotate.": "Programme ta première ligne de code de zéro pour faire pivoter ton collectible.",
    "3 - Collect the collectibles": "3 - Collecter les collectibles",
    "Make each collectible disappear and spawn a cool particle effect when the player touches it.": "Fais disparaître chaque collectible et spawne un effet de particules sympa quand le joueur le touche.",
    "4 - Programming Essentials: More things to try": "4 - Essentiels de Programmation : Pour aller plus loin",
    "Programming Essentials: More things to try": "Essentiels de Programmation : Pour aller plus loin",
    "Open the programming scene": "Ouvrir la scène de programmation",
    "The first thing you need to do is open the new scene for this tutorial.": "La première chose à faire est d'ouvrir la nouvelle scène pour ce tutoriel.",
    "Add a player to the scene": "Ajouter un joueur dans la scène",
    "Create a new PlayerController script": "Créer un nouveau script PlayerController",
    "Apply the script to the Player GameObject": "Appliquer le script au GameObject Player",
    "Open the PlayerController script in a script editor": "Ouvrir le script PlayerController dans un éditeur de scripts",
    "Copy and paste code and save": "Copier-coller du code et sauvegarder",
    "Set the camera as a child of the player": "Définir la caméra comme enfant du joueur",
    "Edit player properties in Play mode": "Modifier les propriétés du joueur en mode Play",
    "Add a movement script": "Ajouter un script de mouvement",
    "Add a collectible GameObject in front of the player": "Ajouter un GameObject collectible devant le joueur",
    "Create and apply a new Collectible script": "Créer et appliquer un nouveau script Collectible",
    "Review the structure of the default script": "Revoir la structure du script par défaut",
    "Plan your rotation code": "Planifier ton code de rotation",
    "Add your first line of code to rotate the collectible": "Ajouter ta première ligne de code pour faire pivoter le collectible",
    "Reduce speed to a decimal float value": "Réduire la vitesse à une valeur float décimale",
    "Declare new rotation speed variable": "Déclarer une nouvelle variable de vitesse de rotation",
    "Create a rotating collectible": "Créer un collectible rotatif",
    "Restrict collisions to the player only": "Restreindre les collisions au joueur uniquement",
    "Declutter the Hierarchy": "Désencombrer la Hierarchy",
    "Allow the player to go through the collectible": "Permettre au joueur de traverser le collectible",
    "Add the OnTriggerEnter function": "Ajouter la fonction OnTriggerEnter",
    "Write a comment": "Écrire un commentaire",
    "Destroy the collectible": "Détruire le collectible",
    "Explore particle effect options": "Explorer les options d'effets de particules",
    "Create and assign a new variable for the Particle": "Créer et assigner une nouvelle variable pour la Particule",
    "Instantiate the particle": "Instancier la particule",
    "Create an interesting path of collectibles": "Créer un chemin intéressant de collectibles",
    "Collect the collectible": "Collecter le collectible",
    "Easy: Add a jump ability": "Facile : Ajouter une capacité de saut",
    "Expert: Make the door open when the player approaches": "Expert : Faire s'ouvrir la porte quand le joueur s'approche",
    "Medium: Use generative AI to simulate sunrise and sunset": "Moyen : Utiliser l'IA générative pour simuler un lever et un coucher de soleil",

    # ── Module 5 – 2D Essentials ──
    "5 |  2D Essentials": "5 |  Essentiels 2D",
    "Learn how developing for 2D differs from 3D as you create a 2D top-down minigame.": "Apprends comment le développement 2D diffère du 3D en créant un mini-jeu 2D en vue de dessus.",
    "1 - Set up a 2D Room": "1 - Configurer une pièce 2D",
    "Set up the 2D player character that the user can move around the room.": "Configure le personnage joueur 2D que l'utilisateur peut déplacer dans la pièce.",
    "2 - Complete your 2D Puzzle Game": "2 - Compléter ton jeu de puzzle 2D",
    "Fill out the 2D room with pushable furniture, collectibles, and a UI.": "Remplis la pièce 2D avec du mobilier poussable, des collectibles et une interface utilisateur.",
    "3 - Add an animated pet": "3 - Ajouter un animal animé",
    "Use the <b>Sprite Editor</b> window to animate a 2D cat or dog sprite sheet.": "Utilise la fenêtre <b>Sprite Editor</b> pour animer une feuille de sprites de chat ou de chien 2D.",
    "4 - 2D Essentials: More things to try": "4 - Essentiels 2D : Pour aller plus loin",
    "2D Essentials: More things to try": "Essentiels 2D : Pour aller plus loin",
    "Explore the 2D scene": "Explorer la scène 2D",
    "Switch to 2D view": "Passer en vue 2D",
    "Add your player character sprite": "Ajouter le sprite de ton personnage joueur",
    "Configure a Rigidbody 2D component": "Configurer un composant Rigidbody 2D",
    "Add the PlayerController2D script": "Ajouter le script PlayerController2D",
    "Lock your aspect ratio": "Verrouiller ton ratio d'aspect",
    "Add a wall": "Ajouter un mur",
    "Add 2D colliders": "Ajouter des colliders 2D",
    "Make the remaining walls": "Créer les murs restants",
    "Set up a 2D room": "Configurer une pièce 2D",
    "Fill out the room": "Remplir la pièce",
    "Add the UI prefab": "Ajouter le prefab UI",
    "Add a rug on the correct layer": "Ajouter un tapis sur le bon calque",
    "Make the furniture pushable": "Rendre le mobilier poussable",
    "Increase the furniture's drag": "Augmenter la traînée du mobilier",
    "Increase the furniture's mass": "Augmenter la masse du mobilier",
    "Add a collectible to the scene": "Ajouter un collectible dans la scène",
    "Design a level full of collectibles": "Concevoir un niveau plein de collectibles",
    "Clean up the Hierarchy window": "Nettoyer la Hierarchy window",
    "Complete your 2D Puzzle Game": "Compléter ton jeu de puzzle 2D",
    "Open the sprite sheet in the Sprite Editor": "Ouvrir la feuille de sprites dans le Sprite Editor",
    "Slice your sprite sheet": "Découper ta feuille de sprites",
    "Animate the sprite sheet": "Animer la feuille de sprites",
    "Make the pet interactable": "Rendre l'animal interactif",
    "Add an animated pet": "Ajouter un animal animé",
    "Easy: Play around with sprite colors": "Facile : Jouer avec les couleurs des sprites",
    "Expert: Make your level more challenging": "Expert : Rendre ton niveau plus difficile",

    # ── Module 6 – Publishing Essentials ──
    "6 |  Publishing Essentials": "6 |  Essentiels de Publication",
    "Combine all of your skills and all of your scenes together into one project to share with others.": "Combine toutes tes compétences et toutes tes scènes dans un seul projet à partager avec d'autres.",
    "1- Build your portfolio project": "1 - Construire ton projet de portfolio",
    "Create a main menu scene to access all your work from one place.": "Crée une scène de menu principal pour accéder à tout ton travail depuis un seul endroit.",
    "2 - Publish to WebGL": "2 - Publier en WebGL",
    "Publish your project as a WebGL build so you can easily share it.": "Publie ton projet en build WebGL pour pouvoir le partager facilement.",
    "3 - Challenge: Add a bonus scene": "3 - Défi : Ajouter une scène bonus",
    "Create a brand new unique bonus scene to your project to make it stand out.": "Crée une toute nouvelle scène bonus unique pour ton projet afin de le démarquer.",
    "4 - Capture a video of your project": "4 - Capturer une vidéo de ton projet",
    "5 - Share your project": "5 - Partager ton projet",
    "Share your work to get credit for completing the entire Pathway.": "Partage ton travail pour obtenir le crédit d'avoir complété l'intégralité du Parcours.",
    "Explore the Main Menu scene": "Explorer la scène du Menu Principal",
    "Add your name": "Ajouter ton nom",
    "Design the menu scene": "Concevoir la scène du menu",
    "Configure the scenes in the build": "Configurer les scènes dans le build",
    "Configure the Player Settings": "Configurer les Player Settings",
    "Build your portfolio project": "Construire ton projet de portfolio",
    "Switch to the Web platform": "Passer à la plateforme Web",
    "Build your project": "Construire ton projet",
    "Publish to Unity Play": "Publier sur Unity Play",
    "Test your game": "Tester ton jeu",
    "Publish to WebGL": "Publier en WebGL",
    "Share your project": "Partager ton projet",
    "Add the Recorder package": "Ajouter le package Recorder",
    "Record the action": "Enregistrer l'action",
    "Capture a video with external software": "Capturer une vidéo avec un logiciel externe",
    "Capture a video of your project": "Capturer une vidéo de ton projet",
    "Set up the bonus scene": "Configurer la scène bonus",
    "Option 1 - Combine all of your 3D rooms together": "Option 1 - Combiner toutes tes pièces 3D",
    "Option 2 - Create your own personal art gallery": "Option 2 - Créer ta propre galerie d'art personnelle",
    "Option 3 - Create a 3D adventure game": "Option 3 - Créer un jeu d'aventure 3D",
    "Challenge: Add a bonus scene": "Défi : Ajouter une scène bonus",
    "Share Your Work on Unity Learn and Complete the Essentials Pathway": "Partage ton travail sur Unity Learn et complète le Parcours Essentials",

    # ── Generic/shared ──
    "Instruction ": "Instruction",
    "'Instruction '": "'Instruction'",
    "Proceed to the next tutorial where you'll finalize the living room.": "Passe au tutoriel suivant où tu finaliseras le salon.",
    "In this first tutorial, you'll set up the 2D player character that the user will control.": "Dans ce premier tutoriel, tu configureras le personnage joueur 2D que l'utilisateur contrôlera.",
}

# ─── YAML String Extraction & Replacement ────────────────────────────────────

def unescape_unity_string(s):
    """Convert Unity YAML escaped string to Python string."""
    # Remove surrounding quotes if present
    if s.startswith('"') and s.endswith('"'):
        s = s[1:-1]
    # Handle escaped characters
    s = s.replace('\\"', '"')
    s = s.replace('\\n', '\n')
    return s


def find_translation(original_raw):
    """
    Find the French translation for an English string.
    original_raw is the raw value from the YAML (may be quoted, may have escape sequences).
    Returns (translated_raw, changed) where translated_raw is ready to write back.
    """
    # Try direct lookup first
    if original_raw in TRANSLATIONS:
        return TRANSLATIONS[original_raw], True

    # Try stripping surrounding single-quotes (some strings in the file have them)
    if original_raw.startswith("'") and original_raw.endswith("'"):
        inner = original_raw[1:-1]
        if inner in TRANSLATIONS:
            return "'" + TRANSLATIONS[inner] + "'", True

    return original_raw, False


def translate_asset_file(filepath):
    """Translate a single .asset file in-place."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    changed = False
    lines = content.split('\n')
    out_lines = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # Check if this line contains m_Untranslated:
        if 'm_Untranslated:' in line:
            indent = len(line) - len(line.lstrip())
            prefix_match = re.match(r'^(\s*m_Untranslated: )(.*)', line)

            if prefix_match:
                prefix = prefix_match.group(1)
                value_start = prefix_match.group(2)

                if not value_start:
                    # Empty value, nothing to translate
                    out_lines.append(line)
                    i += 1
                    continue

                # Check if it's a quoted multiline string
                if value_start.startswith('"') and not (value_start.endswith('"') and len(value_start) > 1 and value_start.count('"') % 2 == 0):
                    # Might be multiline — collect continuation lines
                    full_value = value_start
                    j = i + 1
                    while j < len(lines):
                        next_line = lines[j]
                        # Continuation lines have more indentation or are part of the string
                        next_stripped = next_line.lstrip()
                        next_indent = len(next_line) - len(next_stripped)
                        if next_indent > indent and not re.match(r'\s*\w+:', next_line):
                            full_value += ' ' + next_stripped
                            j += 1
                            if full_value.count('"') % 2 == 0:
                                break
                        else:
                            break

                    translation, was_changed = find_translation(full_value)
                    if was_changed:
                        changed = True
                        out_lines.append(prefix + translation)
                        i = j
                        continue
                    else:
                        # Output original lines
                        out_lines.append(line)
                        for k in range(i + 1, j):
                            out_lines.append(lines[k])
                        i = j
                        continue
                else:
                    # Single-line value
                    translation, was_changed = find_translation(value_start)
                    if was_changed:
                        changed = True
                        out_lines.append(prefix + translation)
                    else:
                        out_lines.append(line)
                    i += 1
                    continue

            # Special handling for m_NextButton and m_DoneButton (legacy fields)
        if re.match(r'\s*m_NextButton: ', line):
            m = re.match(r'^(\s*m_NextButton: )(.*)', line)
            if m:
                val = m.group(2)
                tr, did = find_translation(val)
                if did:
                    changed = True
                    out_lines.append(m.group(1) + tr)
                    i += 1
                    continue

        if re.match(r'\s*m_DoneButton: ', line):
            m = re.match(r'^(\s*m_DoneButton: )(.*)', line)
            if m:
                val = m.group(2)
                tr, did = find_translation(val)
                if did:
                    changed = True
                    out_lines.append(m.group(1) + tr)
                    i += 1
                    continue

        out_lines.append(line)
        i += 1

    if changed:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out_lines))
        return True
    return False


def main():
    translated_count = 0
    skipped_count = 0
    file_count = 0

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        # Skip Media directories
        dirs[:] = [d for d in dirs if d != 'Media']

        for filename in sorted(files):
            if not filename.endswith('.asset'):
                continue

            filepath = os.path.join(root, filename)
            file_count += 1

            if translate_asset_file(filepath):
                rel = os.path.relpath(filepath, TUTORIALS_DIR)
                print(f"  ✓  {rel}")
                translated_count += 1
            else:
                skipped_count += 1

    print(f"\n{file_count} files processed: {translated_count} translated, {skipped_count} unchanged.")


if __name__ == '__main__':
    main()
