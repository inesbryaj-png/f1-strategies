"""Affichage des valeurs en français dans les templates."""

PNEUS = {"SOFT": "Tendre", "MEDIUM": "Médium", "HARD": "Dur",
         "INTERMEDIATE": "Intermédiaire", "WET": "Pluie"}
STATUTS = {"Finished": "Arrivé", "Lapped": "Arrivé, avec au moins un tour de retard",
           "Retired": "Abandon", "Disqualified": "Disqualifié", "Did not start": "Non partant"}


def temps(ms):
    """97284 -> 1:37.284"""
    if ms is None:
        return "–"
    minutes, reste = divmod(int(ms), 60000)
    return f"{minutes}:{reste // 1000:02}.{reste % 1000:03}"


def secondes(ms):
    """24779 -> 24,8 s"""
    return "–" if ms is None else f"{ms / 1000:.1f} s".replace(".", ",")


def ecart(ms):
    """-1000 -> −1,000 s"""
    if ms is None:
        return "–"
    signe = "+" if ms > 0 else "−" if ms < 0 else ""
    return f"{signe}{abs(ms) / 1000:.3f} s".replace(".", ",")


def places(n):
    if n is None:
        return "–"
    return f"+{n}" if n > 0 else str(n).replace("-", "−")


def enregistrer(app):
    app.add_template_filter(temps)
    app.add_template_filter(secondes)
    app.add_template_filter(ecart)
    app.add_template_filter(places)
    app.add_template_filter(lambda d: d.strftime("%d/%m/%Y"), "jour")
    app.add_template_filter(lambda p: PNEUS.get(p, p), "pneu")
    app.add_template_filter(lambda s: STATUTS.get(s, s), "statut")
    app.add_template_filter(lambda v: "–" if v is None else v, "ou_tiret")
