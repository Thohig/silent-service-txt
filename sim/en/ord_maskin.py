"""Maskin, skadekontrollen och trimmen: skälen i rapporterna, systemtavlan och slutrapportens orsaker."""
ROMERSKA = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")

ORD: dict[str, str] = {
    # varför maskin säger nej, och varför reaktorn stannat
    "det brinner i turbinrummet": "there's a fire in the turbine compartment",
    "luften är ren, ingen ventilation behövs": "the air is clean, no need to ventilate",
    "vi måste upp på periskopdjup för att ventilera": "we have to go up to periscope depth to ventilate",
    "det är is ovanför, masten kommer inte upp": "there's ice overhead, the mast won't go up",
    "reaktorn är redan avställd": "the reactor is already shut down",
    "reaktorn är redan i drift eller startar": "the reactor is already on line or starting up",
    "högtrycksluften är förbrukad": "the high-pressure air is spent",
    "tryckvåg": "shock wave", "tryckvågorna": "the shock waves", "kollisionen": "the collision",
    "spontant": "spontaneous",
    # skadorna i rapporterna
    "lätta": "light", "svåra": "heavy",
    "batterirummet": "the battery compartment", "turbinrummet": "the turbine compartment",
    "i batterirummet": "in the battery compartment", "i turbinrummet": "in the turbine compartment",
    "förskeppet": "the bow", "akterskeppet": "the stern", "kölen": "the keel",
    "packboxen": "the packing gland", "rörgenomföringen": "the pipe fitting", "svetsfogen": "the weld seam",
    "sprickan": "the crack",
    "sonaren": "the sonar", "rodren": "the planes",
    "torpedtuberna": "the torpedo tubes", "periskopet": "the periscope", "radion": "the radio",
    "första": "first", "andra": "second", "tredje": "third", "fjärde": "fourth", "femte": "fifth", "sjätte": "sixth",
    "sjunde": "seventh", "åttonde": "eighth", "nionde": "ninth",
    # avdelningarnas anmärkningar (inspektionen och skrovbilden)
    "brand": "fire", "skada": "damage", "skador": "damage", "lågt": "low", "batteriet lågt": "battery low",
    "läcka, den tätas": "leak, being sealed", "vatten": "water", "vatten i kölsvinet": "water in the bilge",
    "utrymd": "evacuated", "halvfull, utrymd och stängd": "half full, evacuated and shut", "snabbstopp": "scram",
    "startar": "starting", "stoppad": "stopped", "rök": "smoke", "ångläcka": "steam leak",
    # avdelningarnas namn i skrovbilden
    "batteri": "battery", "reaktor": "reactor", "el": "electrical", "bostad": "berthing", "akter": "aft",
    # systemtavlan: panelerna (`trim` ensamt är ordern)
    "TRIM": "TRIM", "SAMBAND": "COMMUNICATIONS", "NAVIGATION": "NAVIGATION",
    # systemtavlan: maskin
    "i drift": "on line", "snabbstoppad": "scrammed", "avställd": "shut down", "under uppstart": "starting up",
    "klar om {n} min": "ready in {} min", "framdrivning": "propulsion", "elmotor (smyg)": "electric motor (creep)",
    "högst {n} kn": "max {} kn", "tryckluft": "HP air", "förbrukad": "spent", "skrov": "hull",
    "1 ton ombord": "1 ton aboard", "{n} ton ombord": "{} tons aboard", "torrt": "dry", "koldioxid": "carbon dioxide",
    "besvärande": "irritating", "tät": "dense", "mycket tät": "very dense", "livsfarlig": "deadly",
    "ventilerar": "ventilating", "pågår": "under way", "läckor": "leaks", "t/min": "t/min",
    **{f"{r} {{n}}": f"{r} {{}}" for r in ROMERSKA}, **{f"{r} {{n}} t/min": f"{r} {{}} t/min" for r in ROMERSKA},
    "länspumpar": "bilge pumps", "går": "running", "stoppade": "stopped", "{n} t/min här": "{} t/min here",
    "skotten": "bulkheads", "stängda": "shut", "{n} m (skrovet)": "{} m (hull)",
    # systemtavlan: skadorna
    "roder": "planes", "torpedtuber": "torpedo tubes", "hel": "intact", "lätt skadad": "lightly damaged",
    "skadad": "damaged",
    "svårt skadad": "heavily damaged", "ur funktion": "out of action", "lagas": "under repair",
    "lagas tyst": "under quiet repair", "mer går inte till sjöss": "no more can be done at sea",
    "under vatten": "under water",
    # systemtavlan: trimmen
    "vikt": "weight", "i trim ±{n} t ({})": "in trim ±{} t ({})",
    "tung {n} ±{n} t ({})": "heavy {} ±{} t ({})", "lätt {n} ±{n} t ({})": "light {} ±{} t ({})",
    "lutning": "angle", "rak": "level",
    "{n}° förlig": "{}° bow down", "{n}° akterlig": "{}° stern down",
    "utjämningstank": "comp. tank", "{n} av {n} t": "{} of {} t", "pumpar": "pumps", "hörs": "can be heard",
    "stoppade (kaptenen)": "stopped (captain)", "stilla": "idle", "på {n} m": "at {} m",
    "sjön suger": "sea suction", "djupet slår {n} m": "depth swings {} m", "tornet nära ytan": "sail near the surface",
    # hur båten gick förlorad (slutrapporten)
    "krossad på djupet": "crushed by the depth", "rammad": "rammed",
    "sänkt av jagarens kanoner": "sunk by the destroyer's guns", "torpederad": "torpedoed",
    "skrovet brast": "the hull gave way",
    "vattenfylld": "flooded", "besättningen kvävd av röken": "the crew suffocated by the smoke",
}
