// Shared by all pages. Class names are written out in full for Tailwind.
const readPage = (text) => JSON.parse(text);
const escapeHtml = (text) => String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const formatClock = (ms) => new Date(ms).toLocaleTimeString("de-AT",
  { hour: "2-digit", minute: "2-digit", second: "2-digit", timeZone: "Europe/Vienna" });
const teamName = (team) => team.id
  ? escapeHtml(team.name)
  : `<span class="font-normal italic text-slate-500">${escapeHtml(team.name)}</span>`;
// A court can change from one competition to the other, so "finished" may only be true for one of them.
const courtDone = (c) => c.stage === "finished" ? "Alle Spiele beendet" : `Hier keine ${escapeHtml(c.name)}spiele mehr`;
const clockNow = () => new Date().toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Europe/Vienna" });
// Before the first match of a phase (before the day, in the morning, during lunch) nothing is being played yet.
const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Vienna" }); // 2027-06-19
const notStarted = (c, m) => (page.date && today() < page.date || clockNow() < m.time)
  && !c.matches.some((x) => x.played && x.court === m.court && (x.phase === "group") === (m.phase === "group"));
// The other competition had the court before this match, and it is not yet time to start.
function converting(c, m) {
  const before = page.competitions.flatMap((x) => x.matches.filter((o) => o.court === m.court && o.planned < m.planned)
    .map((o) => ({ c: x, planned: o.planned }))).sort((a, b) => b.planned - a.planned)[0];
  return !!before && before.c !== c && notStarted(c, m);
}
function matchState(c, m, busy) {
  if (converting(c, m)) return "Nach dem Umbau";
  if (busy) return c.breaks.some((b) => b.court === m.court) ? "Nach dem Umbau" : "Später";
  if (!(m.team1.id && m.team2.id)) return "Wartet";
  return notStarted(c, m) ? "Als Nächstes" : "Aktuell";
}
// Short names from teams.json and abbreviated placeholders, for tight spaces.
const shortName = (team) => team.id ? escapeHtml(team.short)
  : teamName(team).replace("Viertelfinale", "VF").replace("Halbfinale", "HF").replace("Verlierer", "Verl.").replace("Spiel um Platz", "Spiel Pl.");
const courtNote = (court) => page.court_notes[court] ? ` <span class="font-normal">(${escapeHtml(page.court_notes[court])})</span>` : "";
// How far a match to come is off the plan. The one being played needs no note.
const delayNote = (m, playing) => playing || m.played || !m.delay ? "" : `${Math.abs(m.delay)} Min. ${m.delay > 0 ? "später" : "früher"}`;
const matchNote = (m) => m.forfeit ? "Wertung (nicht angetreten)" : m.shortened ? "Spiel verkürzt" : "";
const setScores = (m) => m.sets.map(([a, b]) => `${a}:${b}`).join(", ");
const setsWon = (m) => [m.sets.filter(([a, b]) => a > b).length, m.sets.filter(([a, b]) => b > a).length];
// The knockout matches as a tree. Each semifinal stands next to the quarterfinal that leads to it.
function bracket(c, team) {
  const cell = (round, place) => {
    const m = c.matches.find((x) => x.round === round);
    if (!m) return "";
    const line = (t, n) => `<div class="flex justify-between gap-1 ${m.winner === n ? "font-bold" : ""}"><span class="min-w-0 truncate ${team && t.id === team ? "underline" : ""}">${shortName(t)}</span><span class="shrink-0 tabular-nums">${m.played ? setsWon(m)[n - 1] : ""}</span></div>`;
    return `<div class="${place} min-w-0 self-center rounded-lg bg-slate-100 px-2 py-1">${line(m.team1, 1)}${line(m.team2, 2)}</div>`;
  };
  const head = (text) => `<div class="truncate font-bold">${text}</div>`;
  const link = (place) => `<div class="${place} self-center border-t-2 border-slate-400"></div>`;
  return `<div class="grid grid-cols-[minmax(0,1fr)_1rem_minmax(0,1fr)_1rem_minmax(0,1fr)] gap-y-2 leading-tight">
    ${head("Viertelfinale")}<div></div>${head("Halbfinale")}<div></div>${head("Finale")}
    ${cell("QF1", "col-start-1 row-start-2")}${link("col-start-2 row-start-2")}${cell("SF2", "col-start-3 row-start-2")}
    ${cell("QF2", "col-start-1 row-start-3")}${link("col-start-2 row-start-3")}${cell("SF1", "col-start-3 row-start-3")}
    <div class="col-start-4 row-span-2 row-start-2 h-1/2 w-1/2 self-center border-y-2 border-r-2 border-slate-400"></div>
    <div class="col-start-4 row-span-2 row-start-2 ml-2 self-center border-t-2 border-slate-400"></div>
    ${cell("F", "col-start-5 row-span-2 row-start-2")}</div>`;
}
const difference = (row) => (row.plus > row.minus ? "+" : "") + (row.plus - row.minus);
