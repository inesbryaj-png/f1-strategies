// Mode clair ou sombre. Chargé en haut de la page pour éviter un flash de la mauvaise couleur.
// Au premier passage, on suit le réglage de l'ordinateur ; ensuite, le choix est gardé dans le navigateur.
const racine = document.documentElement;
const modeChoisi = localStorage.getItem("theme");
racine.dataset.theme = modeChoisi || (matchMedia("(prefers-color-scheme: dark)").matches ? "sombre" : "clair");

document.addEventListener("DOMContentLoaded", () => {
  const bouton = document.getElementById("theme");
  const nommer = () => {
    bouton.title = racine.dataset.theme === "sombre" ? "Passer en mode clair" : "Passer en mode sombre";
    bouton.setAttribute("aria-label", bouton.title);
  };
  nommer();
  bouton.hidden = false;
  bouton.addEventListener("click", () => {
    racine.dataset.theme = racine.dataset.theme === "sombre" ? "clair" : "sombre";
    localStorage.setItem("theme", racine.dataset.theme);
    nommer();
    document.dispatchEvent(new Event("theme")); // les graphiques se redessinent
  });
});
