const byId = (id) => document.getElementById(id);
const menuButton = byId("menu");
function toggleMenu(open) {
  menuButton.setAttribute("aria-expanded", String(open));
  menuButton.textContent = open ? "Fermer ×" : "Menu ☰";
}
menuButton.onclick = () =>
  toggleMenu(menuButton.getAttribute("aria-expanded") !== "true");
byId("nav").onclick = () => toggleMenu(false);
document.addEventListener("keydown", (e) => {
  if (
    e.key === "Escape" &&
    menuButton.getAttribute("aria-expanded") === "true"
  ) {
    toggleMenu(false);
    menuButton.focus();
  }
});
function showCapture() {
  const school = byId("school").value;
  const screen = byId("screen");
  const img = byId("capture");
  img.src = "assets/demo-" + school + "-" + screen.value + ".png";
  img.alt =
    screen.selectedOptions[0].textContent + " DEMO-" + school.toUpperCase();
  byId("zoom").href = img.src;
}
byId("school").onchange = byId("screen").onchange = showCapture;
const count = byId("count");
function estimate() {
  const n = count.valueAsNumber;
  byId("total").textContent = !count.validity.valid
    ? "Indiquez un effectif entier positif"
    : n <= 100
      ? "430 000 FCFA"
      : n <= 500
        ? "550 000 FCFA"
        : "Sur devis";
}
count.oninput = estimate;
window.addEventListener("pageshow", () => {
  showCapture();
  estimate();
});
function prepareDraft() {
  const school = byId("schoolName").value.trim();
  const slot = byId("slot").value.trim();
  const message = [
    "Bonjour,",
    "Je souhaite organiser une démonstration de NigerSCHOOL de 45 minutes.",
    school && "Établissement : " + school,
    "Cycle : " + byId("cycle").value,
    "Sujet : " + byId("topic").value,
    slot && "Disponibilités : " + slot,
    "Merci de me proposer un créneau par retour d’e-mail.",
  ]
    .filter(Boolean)
    .join("\r\n");
  document.querySelector("textarea").value = message;
  byId("draft").href =
    byId("email").href +
    "?subject=" +
    encodeURIComponent("Demande de démonstration NigerSCHOOL") +
    "&body=" +
    encodeURIComponent(message);
}
const demoForm = document.querySelector("form");
demoForm.addEventListener("input", prepareDraft);
demoForm.addEventListener("submit", (e) => e.preventDefault());
window.addEventListener("pageshow", prepareDraft);
prepareDraft();
