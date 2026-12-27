"""Affichage des valeurs en français dans les templates."""

# Les noms utilisés en F1 : leur première lettre (S, M, H, I, W) est celle affichée sur les pneus.
PNEUS = {"SOFT": "Soft", "MEDIUM": "Medium", "HARD": "Hard",
         "INTERMEDIATE": "Intermediate", "WET": "Wet"}
STATUTS = {"Finished": "Arrivé", "Lapped": "Arrivé, avec au moins un tour de retard",
           "Retired": "Abandon", "Disqualified": "Disqualifié", "Did not start": "Non partant",
           "Withdrew": "Forfait", "Excluded": "Exclu", "Illness": "Pilote malade",
           "Injury": "Pilote blessé", "Injured": "Pilote blessé"}
# Avant 2025, la source donne souvent la cause d'un abandon.
CAUSES = {
    "Accident": "accident", "Alternator": "alternateur", "Battery": "batterie",
    "Brake duct": "écope de frein", "Brakes": "freins", "Broken wing": "aileron cassé",
    "Clutch": "embrayage", "Collision": "collision", "Collision damage": "dégâts après une collision",
    "Cooling system": "refroidissement", "Damage": "voiture endommagée", "Debris": "débris",
    "Differential": "différentiel", "Driver Seat": "baquet", "Drivetrain": "transmission",
    "Driveshaft": "arbre de transmission", "ERS": "système hybride", "Electrical": "panne électrique",
    "Electronics": "électronique", "Engine": "moteur", "Engine fire": "feu au moteur",
    "Engine misfire": "ratés du moteur", "Exhaust": "échappement", "Front wing": "aileron avant",
    "Fuel leak": "fuite d'essence", "Fuel pressure": "pression d'essence", "Fuel pump": "pompe à essence",
    "Fuel system": "circuit d'essence", "Gearbox": "boîte de vitesses", "Heat shield fire": "incendie",
    "Hydraulics": "hydraulique", "Mechanical": "problème mécanique", "Oil leak": "fuite d'huile",
    "Oil pressure": "pression d'huile", "Out of fuel": "panne d'essence", "Overheating": "surchauffe",
    "Pneumatics": "système pneumatique", "Power Unit": "groupe propulseur",
    "Power loss": "perte de puissance", "Puncture": "crevaison", "Radiator": "radiateur",
    "Rear wing": "aileron arrière", "Refuelling": "ravitaillement", "Seat": "baquet",
    "Spark plugs": "bougies", "Spun off": "tête-à-queue", "Steering": "direction",
    "Suspension": "suspension", "Technical": "problème technique", "Throttle": "accélérateur",
    "Track rod": "biellette de direction", "Transmission": "transmission", "Turbo": "turbo",
    "Tyre": "pneu", "Tyre puncture": "crevaison", "Undertray": "fond plat", "Vibrations": "vibrations",
    "Water leak": "fuite d'eau", "Water pressure": "pression d'eau", "Water pump": "pompe à eau",
    "Wheel": "roue", "Wheel nut": "écrou de roue", "Wheel rim": "jante"}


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


def statut(texte):
    """Gearbox -> Abandon (boîte de vitesses). Un statut inconnu reste tel quel."""
    if texte in CAUSES:
        return f"Abandon ({CAUSES[texte]})"
    return STATUTS.get(texte, texte)


def enregistrer(app):
    app.add_template_filter(temps)
    app.add_template_filter(secondes)
    app.add_template_filter(ecart)
    app.add_template_filter(places)
    app.add_template_filter(lambda d: d.strftime("%d/%m/%Y"), "jour")
    app.add_template_filter(lambda p: PNEUS.get(p, p), "pneu")
    app.add_template_filter(statut)
    app.add_template_filter(lambda v: "–" if v is None else v, "ou_tiret")
