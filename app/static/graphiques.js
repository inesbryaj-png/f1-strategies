// Graphiques Chart.js. Les données viennent de la balise <script id="donnees">.
// Les couleurs viennent de style.css : elles changent avec le mode clair ou sombre.
const couleur = (nom) => getComputedStyle(document.documentElement).getPropertyValue(`--${nom}`).trim();
let PILOTES, PNEUS;
function lireCouleurs() {
  PILOTES = [couleur("pilote1"), couleur("pilote2")];
  PNEUS = { SOFT: couleur("soft"), MEDIUM: couleur("medium"), HARD: couleur("hard-trait"),
            INTERMEDIATE: couleur("inter"), WET: couleur("wet") };
  Chart.defaults.color = couleur("discret");
}
const FORMES = { SOFT: "circle", MEDIUM: "triangle", HARD: "rect", INTERMEDIATE: "rectRot", WET: "star" };

const lireDonnees = () => JSON.parse(document.getElementById("donnees").textContent);
const dessiner = (id, config) => {
  const zone = document.getElementById(id);
  if (!zone) return;
  Chart.getChart(zone)?.destroy();
  new Chart(zone, config);
};
// Dessine les graphiques, puis les redessine à chaque changement de mode.
function afficher(graphiques) {
  const tout = () => { lireCouleurs(); graphiques(); };
  tout();
  document.addEventListener("theme", tout);
}

// 97284 -> 1:37.284
function temps(ms) {
  ms = Math.round(ms);
  const s = Math.floor((ms % 60000) / 1000);
  return `${Math.floor(ms / 60000)}:${String(s).padStart(2, "0")}.${String(ms % 1000).padStart(3, "0")}`;
}
const nombre = (n, decimales) => n.toLocaleString("fr-FR", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });

Chart.defaults.font.family = 'system-ui, "Segoe UI", sans-serif';
Chart.defaults.maintainAspectRatio = false;
Chart.defaults.animation = false;

const axe = (titre, plus = {}) => ({ title: { display: true, text: titre }, grid: { color: couleur("trait") }, ...plus });
const axeTemps = (titre) => axe(titre, { ticks: { callback: (v) => temps(v).slice(0, -2) } });

function graphiquesComparaison() {
  const { tours, codes } = lireDonnees();
  const numeros = tours.map((t) => t.numero);
  dessiner("graphique-temps", {
    type: "line",
    data: {
      labels: numeros,
      datasets: codes.map((code, i) => ({
        label: code,
        data: tours.map((t) => t[`temps${i + 1}_ms`]), // null : la ligne est coupée
        borderColor: PILOTES[i], backgroundColor: PILOTES[i],
        borderWidth: 2, pointRadius: 2, pointHoverRadius: 5, pointStyle: i ? "triangle" : "circle",
      })),
    },
    options: {
      interaction: { mode: "index", intersect: false },
      scales: { x: axe("Tour", { grid: { display: false } }), y: axeTemps("Temps au tour") },
      plugins: {
        legend: { labels: { usePointStyle: true } },
        tooltip: { callbacks: { title: (p) => `Tour ${p[0].label}`, label: (p) => `${p.dataset.label} : ${temps(p.raw)}` } },
      },
    },
  });
  dessiner("graphique-ecart", {
    type: "bar",
    data: {
      labels: numeros,
      datasets: [{
        data: tours.map((t) => (t.ecart_ms === null ? null : t.ecart_ms / 1000)),
        // Couleur du pilote le plus rapide sur ce tour
        backgroundColor: tours.map((t) => (t.ecart_ms < 0 ? PILOTES[0] : PILOTES[1])),
        borderRadius: 2,
      }],
    },
    options: {
      interaction: { mode: "index", intersect: false },
      scales: { x: axe("Tour", { grid: { display: false } }), y: axe("Écart (secondes)") },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: {
          title: (p) => `Tour ${p[0].label}`,
          label: (p) => (p.raw === 0 ? "Même temps" : `${codes[p.raw < 0 ? 0 : 1]} plus rapide de ${nombre(Math.abs(p.raw), 3)} s`),
        } },
      },
    },
  });
}

function graphiquesStatistiques() {
  const { arrets, pneus, noms } = lireDonnees();
  dessiner("graphique-arrets", {
    type: "bar",
    data: {
      labels: arrets.map((a) => a.ecurie),
      datasets: [{ data: arrets.map((a) => a.duree_moyenne_ms / 1000), backgroundColor: PILOTES[0], borderRadius: 4, maxBarThickness: 20 }],
    },
    options: {
      indexAxis: "y",
      scales: { x: axe("Temps moyen dans la voie des stands (secondes)", { beginAtZero: true }), y: { grid: { display: false } } },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (p) => `${nombre(p.raw, 1)} s en moyenne, sur ${arrets[p.dataIndex].nb_arrets} arrêt(s)` } },
      },
    },
  });
  dessiner("graphique-pneus", {
    type: "line",
    data: {
      datasets: Object.keys(PNEUS).filter((p) => noms[p]).map((pneu) => ({
        label: noms[pneu],
        data: pneus.filter((l) => l.pneu === pneu).map((l) => ({ x: l.age_pneu, y: l.temps_moyen_ms, n: l.nb_tours })),
        borderColor: PNEUS[pneu], backgroundColor: PNEUS[pneu],
        borderWidth: 2, pointRadius: 3, pointHoverRadius: 6, pointStyle: FORMES[pneu],
      })),
    },
    options: {
      interaction: { mode: "nearest", intersect: false },
      scales: { x: axe("Âge du pneu (tours)", { type: "linear", grid: { display: false }, ticks: { precision: 0 } }), y: axeTemps("Temps moyen") },
      plugins: {
        legend: { labels: { usePointStyle: true } },
        tooltip: { callbacks: {
          title: (p) => `Âge : ${p[0].raw.x} tour(s)`,
          label: (p) => `${p.dataset.label} : ${temps(p.raw.y)} (moyenne de ${p.raw.n} tour(s))`,
        } },
      },
    },
  });
}
