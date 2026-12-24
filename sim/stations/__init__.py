"""Besättningsstationer. Lägg till nya system här."""
from .base import Station
from .bridge import BridgeWatch
from .council import NuclearCouncil
from .damage_control import DamageControlStation
from .daylight import LightWatch
from .engineering import EngineeringStation
from .first_mission import FirstMissionOfficer
from .harbor_officer import HarborOfficer
from .maneuver_trial import ManeuverTrialOfficer
from .navigation import NavigationStation, SetCourse, SetDepth, SetSpeed
from .officer import OfficerStation
from .passage import PassageStation
from .periscope import PeriscopeWatch
from .plot import PlotTeam, QuerySolution, ShowPlot
from .radio import RadioStation
from .sonar_room import SonarRoom
from .starpom import FirstOfficer
from .torpedo_room import TorpedoRoom
from .training import TrainingOfficer
from .trim import TrimStation

# Ordningen är uppdateringsordningen varje tick:
# egen rörelse och teknik först, sedan sensorer, sedan analys och vapen.
# Hamnen före de andra: vid kajen tar den hand om en order (`intercept`), annars gör den ingenting. Överfarten (7.7)
# likaså: bara i världens områden, som manöverprovet (H2) och det första uppdraget (FU1). En ny station läggs först, som migreringarna i `state.py` gör.
DEFAULT_STATIONS: list[type[Station]] = [
    FirstMissionOfficer, ManeuverTrialOfficer, PassageStation, HarborOfficer,
    NavigationStation, EngineeringStation, SonarRoom, OfficerStation, PeriscopeWatch, BridgeWatch,
    RadioStation, PlotTeam, TorpedoRoom, TrainingOfficer, FirstOfficer, LightWatch, TrimStation,
    NuclearCouncil, DamageControlStation,
]

__all__ = [
    "Station", "DEFAULT_STATIONS",
    "NavigationStation", "SetCourse", "SetSpeed", "SetDepth",
    "EngineeringStation", "SonarRoom", "OfficerStation", "PeriscopeWatch", "BridgeWatch", "RadioStation",
    "PlotTeam", "QuerySolution", "ShowPlot", "TorpedoRoom", "TrainingOfficer", "FirstOfficer",
    "LightWatch", "HarborOfficer", "PassageStation", "ManeuverTrialOfficer", "FirstMissionOfficer", "TrimStation", "NuclearCouncil", "DamageControlStation",
]
