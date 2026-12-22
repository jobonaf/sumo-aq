# SPDX-License-Identifier: Apache-2.0
"""Scenari di domanda (tipo di giorno): fattori per categoria, profili orari, pendolarismo. Vedi config/scenari.toml."""
import sys, tomllib

CATS = ("pc", "lcv", "hgv")


def load_scenario(name, path, default_profiles):
    """Ritorna (fattori, profili, casa_lavoro). Senza nome: fattori 1, profili di default, pendolarismo attivo."""
    factors, profiles = {c: 1.0 for c in CATS}, dict(default_profiles)
    if not name:
        return factors, profiles, True
    with open(path, "rb") as f:
        table = tomllib.load(f)
    if name not in table:
        sys.exit(f"scenario '{name}' non definito in {path}; disponibili: {', '.join(table)}")
    s = table[name]
    missing = [f"fattore_{c}" for c in CATS if f"fattore_{c}" not in s]
    if missing:
        sys.exit(f"scenario '{name}': mancano {', '.join(missing)} in {path} (vanno stimati da conteggi, non sono preimpostati)")
    for c in CATS:
        factors[c] = float(s[f"fattore_{c}"])
        if f"profilo_{c}" in s:
            p = s[f"profilo_{c}"]
            if len(p) != 24 or min(p) < 0 or sum(p) <= 0:
                sys.exit(f"scenario '{name}': profilo_{c} deve avere 24 valori non negativi")
            profiles[c] = p
    return factors, profiles, bool(s.get("casa_lavoro", True))
