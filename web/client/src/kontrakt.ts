// Genererad av web/typer.py ur spelets dataklasser. Ändra inte för hand: kör
// `uv run python web/typer.py` (tests/test_klientkontrakt.py vaktar att den är aktuell).

export type Quality = 0 | 1 | 2 | 3;
export const Quality = { DALIG: 0, OSAKER: 1, GOD: 2, SAKER: 3 } as const;

/** sim.sonar_view:BearingTrace */
export interface BearingTrace {
  _typ: "BearingTrace";
  designation: string;
  points: [number, number, number][];
  kind: string;
  held: boolean;
}

/** sim.profile:BottomSounding */
export interface BottomSounding {
  _typ: "BottomSounding";
  t: number;
  depth: number;
  x: number | null;
  y: number | null;
}

/** sim.profile:Cable */
export interface Cable {
  _typ: "Cable";
}

/** sim.durak:CardTable */
export interface CardTable {
  _typ: "CardTable";
  hand: string[];
  playable: boolean[];
  table: string[][];
  trump: string;
  deck: number;
  others: number[];
  attacker: number;
  defender: number;
  turn: string;
  durak: number | null;
  played: number;
  lost: number;
}

/** sim.profile:ChartBottom */
export interface ChartBottom {
  _typ: "ChartBottom";
  points: [number, number][];
}

/** sim.chart:ChartView */
export interface ChartView {
  _typ: "ChartView";
  clock: string;
  area_name: string;
  size_nm: number;
  own: [number, number];
  items: (Mark | Ray | Ring | Track | Note)[];
}

/** sim.systems:Compartment */
export interface Compartment {
  _typ: "Compartment";
  no: number;
  name: string;
  state: string;
  note: string;
  water: number;
}

/** sim.sonar_view:ContactLine */
export interface ContactLine {
  _typ: "ContactLine";
  designation: string;
  classification: string;
  class_quality: Quality;
  bearing: number;
  drift: number | null;
  solution_quality: Quality | null;
  kind: string;
  held: boolean;
}

/** sim.overview:ContactRow */
export interface ContactRow {
  _typ: "ContactRow";
  designation: string;
  kind: string;
  classification: string;
  class_quality: Quality;
  held: boolean;
  bearing: number;
  bearing_age_s: number;
  range_nm: number | null;
  course: number | null;
  speed: number | null;
  quality: Quality | null;
  drift: number | null;
}

/** sim.rooms:Cue */
export interface Cue {
  _typ: "Cue";
  name: string;
  level: number;
  t: number | null;
}

/** sim.profile:DepthTrace */
export interface DepthTrace {
  _typ: "DepthTrace";
  points: [number, number][];
  style: string;
}

/** sim.systems:Flooding */
export interface Flooding {
  _typ: "Flooding";
  tons: number;
  limit: number;
  leaking: boolean;
  closed: boolean;
}

/** sim.events:GameEnded */
export interface GameEnded {
  _typ: "GameEnded";
  t: number;
  outcome: string;
  summary: Record<string, unknown>;
}

/** sim.systems:Gauge */
export interface Gauge {
  _typ: "Gauge";
  panel: string;
  label: string;
  text: string;
  state: string;
  level: number | null;
}

/** sim.rooms:Glow */
export interface Glow {
  _typ: "Glow";
  room: string;
  level: string;
  why: string;
}

/** sim.knowledge:HeardContact */
export interface HeardContact {
  _typ: "HeardContact";
  designation: string;
  classification: string;
  bearing: number;
  se: number;
  warship: boolean;
}

/** sim.profile:HeardEvent */
export interface HeardEvent {
  _typ: "HeardEvent";
  t: number;
  kind: string;
  symbol: string;
  style: string;
  near: boolean;
}

/** sim.sonar_view:HeardMark */
export interface HeardMark {
  _typ: "HeardMark";
  t: number;
  kind: string;
  bearing: number;
  symbol: string;
  style: string;
  designation: string | null;
}

/** sim.periscope:IceBearing */
export interface IceBearing {
  _typ: "IceBearing";
  bearing: number;
  edge_nm: number | null;
  ridged: boolean;
}

/** sim.profile:IceSounding */
export interface IceSounding {
  _typ: "IceSounding";
  t: number;
  thickness: number;
  draft: number;
  open: boolean;
  usable: boolean;
}

/** sim.periscope:LandBearing */
export interface LandBearing {
  _typ: "LandBearing";
  bearing: number;
  range_nm: number;
}

/** sim.profile:Level */
export interface Level {
  _typ: "Level";
  depth: number;
  label: string;
  style: string;
  char: string;
}

/** sim.overview:Line */
export interface Line {
  _typ: "Line";
  panel: string;
  label: string;
  text: string;
  state: string;
}

/** sim.sonar_view:LostMark */
export interface LostMark {
  _typ: "LostMark";
  t: number;
  designation: string;
  bearing: number;
}

/** sim.world_map:MapBoat */
export interface MapBoat {
  _typ: "MapBoat";
  name: string;
  area: string;
  to: string | null;
  told: string;
}

/** sim.chart:Mark */
export interface Mark {
  _typ: "Mark";
  x: number;
  y: number;
  symbol: string;
  style: string;
  label: string;
  quality: Quality | null;
  faded: boolean;
  layer: number;
}

/** sim.chart:Note */
export interface Note {
  _typ: "Note";
  text: string;
  quality: Quality | null;
}

/** sim.overview:OverviewView */
export interface OverviewView {
  _typ: "OverviewView";
  clock: string;
  items: (ContactRow | Line)[];
}

/** sim.sonar_view:OwnHeading */
export interface OwnHeading {
  _typ: "OwnHeading";
  points: [number, number][];
}

/** sim.sonar_view:OwnMark */
export interface OwnMark {
  _typ: "OwnMark";
  t: number;
  kind: string;
  symbol: string;
}

/** sim.events:OwnSoundMade */
export interface OwnSoundMade {
  _typ: "OwnSoundMade";
  t: number;
  kind: string;
}

/** sim.sonar_view:OwnTurn */
export interface OwnTurn {
  _typ: "OwnTurn";
  t: number;
  course_from: number;
  course_to: number;
}

/** sim.periscope:PeriscopePicture */
export interface PeriscopePicture {
  _typ: "PeriscopePicture";
  t: number;
  day: boolean;
  visibility_nm: number;
  own_course: number;
  eye: string;
  objects: SightedObject[];
  sector: number | null;
  ice: IceBearing[];
  land: LandBearing[];
  phase: string;
  morning: boolean;
  sun: [number, number] | null;
  moon: [number, number, number, boolean] | null;
  sea_state: number;
  power: string;
  cloud: number;
  weather: string | null;
}

/** sim.profile:ProfileNote */
export interface ProfileNote {
  _typ: "ProfileNote";
  text: string;
  quality: Quality | null;
}

/** sim.profile:ProfileView */
export interface ProfileView {
  _typ: "ProfileView";
  clock: string;
  now: number;
  start_clock: number;
  depth: number;
  ordered_depth: number;
  speed: number;
  course: number;
  items: (Level | DepthTrace | BottomSounding | ChartBottom | IceSounding | HeardEvent | Cable | ProfileNote)[];
  astern: boolean;
}

/** sim.chart:Ray */
export interface Ray {
  _typ: "Ray";
  x: number;
  y: number;
  bearing: number;
  length: number;
  style: string;
  label: string;
  quality: Quality | null;
  faded: boolean;
  layer: number;
}

/** sim.reports:Report */
export interface Report {
  _typ: "Report";
  t_due: number;
  speaker: string;
  type: string;
  data: Record<string, unknown>;
  role: string;
  quality: Quality | null;
  alarm: boolean;
  kind: string;
  text: string;
  speech: string;
  table: string[][] | null;
  table_header: string[] | null;
  rank: number;
  spoken: boolean;
}

/** sim.events:ReportDelivered */
export interface ReportDelivered {
  _typ: "ReportDelivered";
  t: number;
  report: Report;
}

/** sim.chart:Ring */
export interface Ring {
  _typ: "Ring";
  x: number;
  y: number;
  radius: number;
  style: string;
  quality: Quality | null;
  layer: number;
}

/** sim.rooms:RoomLine */
export interface RoomLine {
  _typ: "RoomLine";
  key: string;
  text: string;
  tone: string;
}

/** sim.rooms:RoomsView */
export interface RoomsView {
  _typ: "RoomsView";
  at: string;
  captain_at: string;
  glows: Glow[];
  lines: RoomLine[];
  senses: Sense[];
  cues: Cue[];
  call: string | null;
}

/** sim.rooms:Sense */
export interface Sense {
  _typ: "Sense";
  key: string;
  text: string;
}

/** sim.periscope:SightedObject */
export interface SightedObject {
  _typ: "SightedObject";
  kind: string;
  label: string;
  bearing: number;
  range_nm: number;
  range_quality: Quality;
  designation: string | null;
  visible: string;
  aob: number | null;
  aob_quality: Quality;
  course: number | null;
  speed: number | null;
  lights: string[];
  detail: string;
  seen_t: number;
}

/** sim.sonar_view:SolutionTrace */
export interface SolutionTrace {
  _typ: "SolutionTrace";
  designation: string;
  points: [number, number][];
  quality: Quality;
  kind: string;
}

/** sim.sonar_view:SonarView */
export interface SonarView {
  _typ: "SonarView";
  clock: string;
  now: number;
  start_clock: number;
  course: number;
  items: (BearingTrace | TorpedoTrace | HeardMark | LostMark | SolutionTrace | TargetTurn | OwnHeading | OwnTurn | OwnMark | ContactLine)[];
}

/** sim.events:SoundHeard */
export interface SoundHeard {
  _typ: "SoundHeard";
  t: number;
  kind: string;
  bearing: number;
  designation: string | null;
  practice: boolean;
  detail: string;
  se: number;
}

/** sim.game:StatusSnapshot */
export interface StatusSnapshot {
  _typ: "StatusSnapshot";
  clock: number;
  sim_time: number;
  course: number;
  ordered_course: number;
  speed: number;
  ordered_speed: number;
  depth: number;
  ordered_depth: number;
  changing: string[];
  time_scale: number;
  contacts_held: string[];
  reactor: string;
  propulsion: string;
  battery: number;
  hull: number;
  test_depth: number;
  crush_depth: number;
  flooding: number;
  periscope_depth: boolean;
  surfaced: boolean;
  masts_up: boolean;
  radar_up: boolean;
  transmitting: boolean;
  blowing: boolean;
  cavitating: boolean;
  suggestion: string | null;
  question: boolean;
  over: boolean;
  sea_noise: number;
  under_ice: boolean;
  fire: boolean;
  smoke: number;
  ventilating: boolean;
  on_bottom: boolean;
  bridge: string;
  periscope: string | null;
  periscope_train: number;
  periscope_up_s: number;
  periscope_power: string;
  periscope_optic: string;
  night: boolean;
  hunted: boolean;
  contact_kinds: string[];
  contact_bearings: (number | null)[];
  command: string;
  captain_at: string;
  phone: string | null;
  sleeping: boolean;
  order_day: number | null;
  days: number;
  date: string | null;
  decision: string | null;
  decision_why: string | null;
  door: string | null;
  pitch: number;
  plane_load: number;
  astern: boolean;
  ordered_astern: boolean;
  pumps: string | null;
  leak_rate: number;
  repairing: string | null;
  hushed: boolean;
  cards: CardTable | null;
  max_speed: number;
  spool: string | null;
  spool_paused: boolean;
  notes: [string, string][];
  directives: [string, string, string] | null;
  tour: string | null;
}

/** sim.systems:SystemsView */
export interface SystemsView {
  _typ: "SystemsView";
  clock: string;
  items: (Gauge | Compartment | TubeRack | TrimTanks | Flooding)[];
}

/** sim.sonar_view:TargetTurn */
export interface TargetTurn {
  _typ: "TargetTurn";
  t: number;
  designation: string;
  bearing: number;
}

/** sim.events:TimeScaleChanged */
export interface TimeScaleChanged {
  _typ: "TimeScaleChanged";
  t: number;
  scale: number;
  reason: string;
}

/** sim.sonar_view:TorpedoTrace */
export interface TorpedoTrace {
  _typ: "TorpedoTrace";
  label: string;
  points: [number, number, number][];
  hostile: boolean;
  held: boolean;
}

/** sim.chart:Track */
export interface Track {
  _typ: "Track";
  points: [number, number][];
  style: string;
  layer: number;
  char: string | null;
}

/** sim.systems:TrimTanks */
export interface TrimTanks {
  _typ: "TrimTanks";
  fore: number;
  compensating: number;
  aft: number;
  pitch: number;
}

/** sim.systems:TubeRack */
export interface TubeRack {
  _typ: "TubeRack";
  tubes: ([number, string | null, string | null, number])[];
}

/** sim.world_map:WorldMapView */
export interface WorldMapView {
  _typ: "WorldMapView";
  area: string;
  own: string;
  date: string;
  phase: string | null;
  phase_told: string;
  boats: MapBoat[];
}

/** Klassnamnet på tråden (`modul:Klass`) → `_typ`. */
export const KLASSER: Record<string, string> = {
  "sim.sonar_view:BearingTrace": "BearingTrace",
  "sim.profile:BottomSounding": "BottomSounding",
  "sim.profile:Cable": "Cable",
  "sim.durak:CardTable": "CardTable",
  "sim.profile:ChartBottom": "ChartBottom",
  "sim.chart:ChartView": "ChartView",
  "sim.systems:Compartment": "Compartment",
  "sim.sonar_view:ContactLine": "ContactLine",
  "sim.overview:ContactRow": "ContactRow",
  "sim.rooms:Cue": "Cue",
  "sim.profile:DepthTrace": "DepthTrace",
  "sim.systems:Flooding": "Flooding",
  "sim.events:GameEnded": "GameEnded",
  "sim.systems:Gauge": "Gauge",
  "sim.rooms:Glow": "Glow",
  "sim.knowledge:HeardContact": "HeardContact",
  "sim.profile:HeardEvent": "HeardEvent",
  "sim.sonar_view:HeardMark": "HeardMark",
  "sim.periscope:IceBearing": "IceBearing",
  "sim.profile:IceSounding": "IceSounding",
  "sim.periscope:LandBearing": "LandBearing",
  "sim.profile:Level": "Level",
  "sim.overview:Line": "Line",
  "sim.sonar_view:LostMark": "LostMark",
  "sim.world_map:MapBoat": "MapBoat",
  "sim.chart:Mark": "Mark",
  "sim.chart:Note": "Note",
  "sim.overview:OverviewView": "OverviewView",
  "sim.sonar_view:OwnHeading": "OwnHeading",
  "sim.sonar_view:OwnMark": "OwnMark",
  "sim.events:OwnSoundMade": "OwnSoundMade",
  "sim.sonar_view:OwnTurn": "OwnTurn",
  "sim.periscope:PeriscopePicture": "PeriscopePicture",
  "sim.profile:ProfileNote": "ProfileNote",
  "sim.profile:ProfileView": "ProfileView",
  "sim.chart:Ray": "Ray",
  "sim.reports:Report": "Report",
  "sim.events:ReportDelivered": "ReportDelivered",
  "sim.chart:Ring": "Ring",
  "sim.rooms:RoomLine": "RoomLine",
  "sim.rooms:RoomsView": "RoomsView",
  "sim.rooms:Sense": "Sense",
  "sim.periscope:SightedObject": "SightedObject",
  "sim.sonar_view:SolutionTrace": "SolutionTrace",
  "sim.sonar_view:SonarView": "SonarView",
  "sim.events:SoundHeard": "SoundHeard",
  "sim.game:StatusSnapshot": "StatusSnapshot",
  "sim.systems:SystemsView": "SystemsView",
  "sim.sonar_view:TargetTurn": "TargetTurn",
  "sim.events:TimeScaleChanged": "TimeScaleChanged",
  "sim.sonar_view:TorpedoTrace": "TorpedoTrace",
  "sim.chart:Track": "Track",
  "sim.systems:TrimTanks": "TrimTanks",
  "sim.systems:TubeRack": "TubeRack",
  "sim.world_map:WorldMapView": "WorldMapView",
};
