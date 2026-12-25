"""Slutrapporten: starpoms berättelse om patrullen (`sim/patrol_report.py`) och uppgifternas utfall."""
from .ord_scenarier import med_punkt

_TAL = {"två": "two", "tre": "three", "fyra": "four", "fem": "five", "sex": "six", "sju": "seven", "åtta": "eight",
        "nio": "nine", "tio": "ten", "elva": "eleven", "tolv": "twelve"}


def _antal(ett: str, manga: str, one: str, many: str) -> dict[str, str]:
    """Antalet med ord, som `fmt.count` skriver det: "en minut", "två minuter" … "13 minuter"."""
    return {ett: f"one {one}", **{f"{sv} {manga}": f"{en} {many}" for sv, en in _TAL.items()},
            f"{{n}} {manga}": f"{{}} {many}"}


# hur meningarna börjar, och det som hände då
_NAR = {"klockan {n}": "at {}", "den {n} oktober klockan {n}": "on {} October at {}",
        "den {n} november klockan {n}": "on {} November at {}"}
_HANDE = {
    "började {} patrullen i {}": "{} began the patrol in {}",
    "tog zampoliten upp frågan om kärnladdningen": "the zampolit raised the question of the nuclear warhead",
    "tog zampoliten upp frågan om kärnladdningen, och vi höll ut":
        "the zampolit raised the question of the nuclear warhead, and we held out",
    "tog zampoliten upp frågan om kärnladdningen, och vi gick upp":
        "the zampolit raised the question of the nuclear warhead, and we surfaced",
    "tog zampoliten upp frågan om kärnladdningen, och vi sköt":
        "the zampolit raised the question of the nuclear warhead, and we fired",
    "sköt vi {}": "we fired {}", "sköt vi den första av {}": "we fired the first of {}",
    "sköt vi {}; torpedrummet räknade till {}": "we fired {}; the torpedo room counted {}",
    "sköt vi den första av {}; torpedrummet räknade till {}": "we fired the first of {}; the torpedo room counted {}",
    "fick fienden kontakt med oss och jagade oss i {}": "the enemy gained contact on us and hunted us for {}",
    "fick fienden kontakt med oss och jagade oss i {}, med {}": "the enemy gained contact on us and hunted us for {}, "
    "with {}",
    "fick fienden kontakt med oss och jagade oss i {}; det var den längsta av {}":
        "the enemy gained contact on us and hunted us for {}; it was the longest of {}",
    "fick fienden kontakt med oss och jagade oss i {}, med {}; det var den längsta av {}":
        "the enemy gained contact on us and hunted us for {}, with {}; it was the longest of {}",
    "fick fienden kontakt med oss och jagade oss i {}; det var den längsta av två jakter":
        "the enemy gained contact on us and hunted us for {}; it was the longer of two",
    "fick fienden kontakt med oss och jagade oss i {}, med {}; det var den längsta av två jakter":
        "the enemy gained contact on us and hunted us for {}, with {}; it was the longer of two",
    "sände vi en rapport till staben": "we sent a report to the staff",
    "sände vi den senaste av {} till staben": "we sent the last of {} to the staff",
    "lämnade vi {} på väg till nästa område": "we left {} on our way to the next area",
    "lämnade vi {} på stabens order": "we left {} on the staff's orders",
    "låg vi i ytläge med fienden omkring oss, och patrullen var slut":
        "we lay on the surface with the enemy around us, and the patrol was over",
    "avbröt kaptenen patrullen": "the captain broke off the patrol",
    "hade vi avfyrat kärnladdningen, och patrullen var slut": "we had fired the nuclear warhead, and the patrol was over",
    "slutar loggboken, i ytläge": "the logbook ends, on the surface",
    "slutar loggboken, på {n} meters djup": "the logbook ends, at a depth of {} meters",
    "kallade staben hem oss": "the staff recalled us", "var uppgiften löst": "the task was accomplished",
    "var patrullen slut": "the patrol was over",
}

ORD: dict[str, str] = med_punkt({
    **{f"{nar} {sv}{p}": f"{at} {en}{p}" for nar, at in _NAR.items() for sv, en in _HANDE.items()
       for p in (("",) if sv[-1] == "}" else ("", "."))},
    "vi hörde inga andra fartyg": "we heard no other ships",
    "plottet hade {}": "the plot had {}", "plottet hade {}: {}": "the plot had {}: {}",
    "plottet hade {}, bland dem {}": "the plot had {}, among them {}", "en konvoj": "a convoy",
    "{} med övningsladdningar": "{} of signal charges", "{} med skarpa sjunkbomber": "{} of live depth charges",
    **_antal("en kontakt", "kontakter", "contact", "contacts"),
    **_antal("en jagare eller patrullbåt", "jagare eller patrullbåtar",
             "destroyer or patrol boat", "destroyers or patrol boats"),
    **_antal("en främmande ubåt", "främmande ubåtar", "foreign submarine", "foreign submarines"),
    **_antal("en fällning", "fällningar", "pattern", "patterns"),
    **{k: v for k, v in _antal("en träff", "träffar", "hit", "hits").items() if k != "{n} träffar"},     # i ord_befal
    **_antal("en torped", "torpeder", "torpedo", "torpedoes"), **_antal("en rapport", "rapporter", "report", "reports"),
    **_antal("en jakt", "jakter", "hunt", "hunts"), **_antal("en minut", "minuter", "minute", "minutes"),
    **_antal("en timme", "timmar", "hour", "hours"),
    "en och en halv timme": "one and a half hours", "{n} och en halv timme": "{} and a half hours",
    **{f"{sv} och en halv timme": f"{en} and a half hours" for sv, en in _TAL.items()},
    # paret (BK2, `paret.company_lines`)
    **{f"Vi seglade tillsammans med {{}} i {{}}{sv}{p}": f"We sailed together with {{}} for {{}}{en}{p}" for p in ("", ".") for sv, en in
       (("", ""), (" och löste ett gemensamt uppdrag", " and accomplished one joint mission"),
        (" och löste {} gemensamma uppdrag", " and accomplished {} joint missions"))},
    # uppgifternas utfall (`theatre.Task.result`) och orsaken när en egen båt sänkts
    "rapporterad": "reported", "fotograferad": "photographed", "missad": "missed",
    "genomförd": "completed", "undkommen": "escaped",
    "utbytt": "replaced", "avbruten": "broken off", "borta": "gone", "{} sänkt av egen torped": "{} sunk by our own torpedo",
})
