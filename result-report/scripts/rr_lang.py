"""Per-language label dictionary shared by every renderer. English is the default; French is a duplicate build
from the same content file. Add a language by adding one entry to each dictionary (a missing key raises)."""

LABELS = {
    "en": {
        "html_lang": "en", "background": "Background", "definitions": "Definitions", "fixed_decisions": "Fixed decisions",
        "derived": "Derived properties", "question": "The question", "pipeline": "How the data is processed",
        "explorer": "Explore the data", "results": "Results", "conjectures": "Conjectures",
        "worked_example": "Worked example", "real": "real data", "made": "made-up data", "source": "Source",
        "status": "Status", "proven": "proven", "plausible": "plausible", "measured": "measured", "conjecture": "conjecture",
        "why_unproven": "Why it is not established", "basis": "Basis", "inputs": "Inputs", "outputs": "Outputs",
        "final_outcome": "final outcome", "rows": "rows", "columns": "columns", "dropped": "Rows removed here",
        "details": "Details", "figure_origin": "Figure data", "date": "Date", "checked": "Premises checked against the code on", "none": "none", "close": "Close",
        "explore_stage": "Explore the data of this stage", "pick_stage": "Stage", "filter": "Filter rows",
        "sample_note": "rows shown (evenly spaced sample of", "col_name": "column", "col_type": "type",
        "col_summary": "summary", "missing": "missing", "start": "Start of the report", "of": "of",
        "units_say": [(r"(?<=\d)\s?(?:mm²|mm2|mm\^2)", " square millimetres"), (r"(?<=\d)\s?mm/s\b", " millimetres per second"),
                      (r"(?<=\d)\s?mm\b", " millimetres"), (r"(?<=\d)\s?cm\b", " centimetres"), (r"(?<=\d)\s?ms\b", " milliseconds"),
                      (r"(?<=\d)\s?Hz\b", " hertz"), (r"(?<=\d)\s?%", " percent"), (r"\s×\s", " times ")],
        "decimal": ".", "voice": "en-US-JennyNeural", "rate": "+0%", "srt_lang": "eng", "pause_s": 0.3,
        "kind_action": "Action: a processing step", "kind_object": "Object: data passed between steps",
        "kind_datastore": "Data store: a saved file", "kind_decision": "Decision: a check with guarded exits",
        "kind_fork": "Fork: both branches run", "kind_join": "Join: waits for both inputs", "kind_start": "Start",
        "kind_final": "End of a path", "kind_note": "Note", "kind_connector": "Connector: the flow continues at the same letter",
        "legend_action": "Action (rounded box): a processing step",
        "legend_object": "Object (square box): data passed on, written name : type",
        "legend_datastore": "Data store: a saved file, real name",
        "legend_decision": "Decision (diamond): a check; exits carry [guards]",
        "legend_fork": "Fork / join bar: split into parallel branches / wait for all",
        "legend_join": "Fork / join bar: split into parallel branches / wait for all",
        "legend_start": "Start", "legend_final": "End of a path", "legend_connector": "Connector: the flow continues at the same letter",
        "legend_note": "Note", "legend_flow": "Flow of data or control",
        "legend_new": "Dashed outline + new tag: changed or added in this work",
        "legend_highlight": "Dashed ring: the step this report is about",
        "legend_upstream": "Grey + upstream tag: done before this work",
        "legend_planned": "Striped + planned tag: not yet implemented",
        "tag_new": "new", "tag_upstream": "upstream", "tag_planned": "planned",
        "map_help": "Click a box with a thick outline to open the level below; click any other box for its details. The path above the map goes back up; See also links jump to related steps.",
        "diagram_help": "Click any box to highlight its flows and open its description. Incoming flows turn solid blue, outgoing flows dashed green. Esc or a click on empty space clears the selection.",
    },
    "fr": {
        "html_lang": "fr", "background": "Contexte", "definitions": "Définitions", "fixed_decisions": "Décisions fixées",
        "derived": "Propriétés déduites", "question": "La question", "pipeline": "Comment les données sont traitées",
        "explorer": "Explorer les données", "results": "Résultats", "conjectures": "Conjectures",
        "worked_example": "Exemple chiffré", "real": "données réelles", "made": "données inventées", "source": "Source",
        "status": "Statut", "proven": "démontré", "plausible": "plausible", "measured": "mesuré", "conjecture": "conjecture",
        "why_unproven": "Pourquoi ce n'est pas établi", "basis": "Fondement", "inputs": "Entrées", "outputs": "Sorties",
        "final_outcome": "résultat final", "rows": "lignes", "columns": "colonnes", "dropped": "Lignes retirées ici",
        "details": "Détails", "figure_origin": "Données de la figure", "date": "Date", "checked": "Prémisses vérifiées contre le code le", "none": "aucune", "close": "Fermer",
        "explore_stage": "Explorer les données de cette étape", "pick_stage": "Étape", "filter": "Filtrer les lignes",
        "sample_note": "lignes affichées (échantillon régulier de", "col_name": "colonne", "col_type": "type",
        "col_summary": "résumé", "missing": "manquantes", "start": "Début du rapport", "of": "sur",
        "units_say": [(r"(?<=\d)\s?(?:mm²|mm2|mm\^2)", " millimètres carrés"), (r"(?<=\d)\s?mm/s\b", " millimètres par seconde"),
                      (r"(?<=\d)\s?mm\b", " millimètres"), (r"(?<=\d)\s?cm\b", " centimètres"), (r"(?<=\d)\s?ms\b", " millisecondes"),
                      (r"(?<=\d)\s?Hz\b", " hertz"), (r"(?<=\d)\s?%", " pour cent"), (r"\s×\s", " fois ")],
        "decimal": ",", "voice": "fr-FR-DeniseNeural", "rate": "+20%", "srt_lang": "fra", "pause_s": 0.3,
        "kind_action": "Action : une étape de traitement", "kind_object": "Objet : données transmises entre étapes",
        "kind_datastore": "Fichier : données enregistrées", "kind_decision": "Décision : un test à sorties gardées",
        "kind_fork": "Fork : les deux branches s'exécutent", "kind_join": "Join : attend les deux entrées",
        "kind_start": "Début", "kind_final": "Fin d'un chemin", "kind_note": "Note",
        "kind_connector": "Connecteur : le flux continue à la même lettre",
        "legend_action": "Action (boîte arrondie) : une étape de traitement",
        "legend_object": "Objet (boîte carrée) : données transmises, écrit nom : type",
        "legend_datastore": "Fichier : données enregistrées, nom réel",
        "legend_decision": "Décision (losange) : un test ; les sorties portent des [gardes]",
        "legend_fork": "Barre fork / join : séparation en branches parallèles / attente de toutes",
        "legend_join": "Barre fork / join : séparation en branches parallèles / attente de toutes",
        "legend_start": "Début", "legend_final": "Fin d'un chemin", "legend_connector": "Connecteur : le flux continue à la même lettre",
        "legend_note": "Note", "legend_flow": "Flux de données ou de contrôle",
        "legend_new": "Contour pointillé + étiquette nouveau : modifié ou ajouté dans ce travail",
        "legend_highlight": "Anneau pointillé : l'étape dont parle ce rapport",
        "legend_upstream": "Gris + étiquette amont : fait avant ce travail",
        "legend_planned": "Hachuré + étiquette prévu : pas encore implémenté",
        "tag_new": "nouveau", "tag_upstream": "amont", "tag_planned": "prévu",
        "map_help": "Cliquez sur une boîte à contour épais pour ouvrir le niveau inférieur; cliquez sur une autre boîte pour ses détails. Le chemin au-dessus de la carte permet de remonter; les liens Voir aussi mènent aux étapes liées.",
        "diagram_help": "Cliquez sur une boîte pour mettre ses flux en évidence et ouvrir sa description. Les flux entrants deviennent bleus pleins, les sortants verts pointillés. Échap ou un clic dans le vide efface la sélection.",
    },
}

KNOWN_LANGS = set(LABELS)


def labels(lang):
    if lang not in LABELS:
        raise ValueError(f"language {lang!r} has no label dictionary in rr_lang.py (known: {sorted(LABELS)})")
    return LABELS[lang]


def check_dictionaries():
    ref = set(LABELS["en"])
    for lang, d in LABELS.items():
        if set(d) != ref:
            raise ValueError(f"label dictionary {lang} differs from en: missing {sorted(ref - set(d))}, extra {sorted(set(d) - ref)}")


check_dictionaries()
