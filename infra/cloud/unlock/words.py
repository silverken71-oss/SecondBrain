"""Liste de mots français courants (sans accent, faciles à taper sur un téléphone).
Sert uniquement à proposer une phrase secrète. Aucun secret ici."""

WORDS = """
abeille accord acier adresse agneau aiguille aimant alarme album algue allee amande ananas ancre animal anneau
arbre argent armoire arrosoir assiette atelier aurore avion avoine bagage balcon balle bambou banane banc barque
bassin bateau beurre biche billet biscuit blason bocal boisson bonbon botte bouchon boulet bouquet bourse bouton
branche brique brosse bruyere bureau cabane cadeau cahier caillou calme camion canard canif carafe carnet carotte
carreau cascade cerise chaise chalet chameau champ chanson chapeau charbon chateau chemin cheval cheveu chevre
cigale cinema ciseau citron clairon classe clavier clocher cloche coccinelle coffre colline comete concert copain
coquille corbeille corde cornet coton coussin couteau crayon creme cuisine cuivre cygne dauphin dentelle desert
dessin diamant dimanche domino dragon drapeau eclair ecole ecureuil eglise elan emeraude enclume encre epice
epingle escalier etable etoile etang falaise farine fenetre ferme feuille ficelle filet flamme fleur flute
foret fourmi fraise fromage fusee galet gant garage gateau gazelle genou girafe glace gomme gourde grenier
grotte guitare hamac harpe hibou hirondelle horloge hublot igloo image insecte ile jardin jonquille journal
jumelles kayak kiwi lac laine lampe lapin lavande legume lettre levres liberte lilas limonade lion livre loupe
lumiere lune lutin machine maison mandarine manteau maree marmite marteau masque matin melon menthe miel miroir
montagne moulin mouton muguet musee nacre navire neige nuage nuit noisette noyau oasis oiseau olive orage
orange orchidee ours outil ouvrier page palmier panier papillon parapluie parfum pave peigne peinture pelouse
pendule perle piano pinceau pirate plage plume poire pomme pont porte poterie poulain prairie prune puits
puzzle quai radis rameau raisin rayon renard riviere robinet rocher romarin rose rouleau ruche ruisseau sable
sabot sapin saule savon scarabee seau sentier serpent sifflet sirop soleil sommet sorbet souris stylo sucre
tableau tambour tapis tasse tigre tilleul timbre tomate tonneau tortue tourbillon tracteur traineau trefle
trompette tulipe tunnel vague valise vallee velo velours verger violette violon voilier volcan
voyage wagon yaourt zebre
""".split()

assert len(WORDS) == len(set(WORDS)), "mots en double"
