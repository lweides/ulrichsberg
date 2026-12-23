// Shared by both pages. Class names are written out in full for Tailwind.
const readPage = (text) => JSON.parse(text);
const escapeHtml = (text) => String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const formatClock = (ms) => new Date(ms).toLocaleTimeString("de-AT",
  { hour: "2-digit", minute: "2-digit", second: "2-digit", timeZone: "Europe/Vienna" });
const teamName = (team) => team.id
  ? escapeHtml(team.name)
  : `<span class="font-normal italic text-slate-500">${escapeHtml(team.name)}</span>`;
const matchNote = (m) => m.forfeit ? "Wertung (nicht angetreten)" : m.shortened ? "Spiel verkürzt" : "";
const setScores = (m) => m.sets.map(([a, b]) => `${a}:${b}`).join(", ");
const setsWon = (m) => [m.sets.filter(([a, b]) => a > b).length, m.sets.filter(([a, b]) => b > a).length];
const difference = (row) => (row.plus > row.minus ? "+" : "") + (row.plus - row.minus);
