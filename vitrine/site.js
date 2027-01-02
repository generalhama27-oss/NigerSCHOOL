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
document.querySelector("form").onsubmit = (event) => {
  event.preventDefault();
  const url = new URL(
    "https://github.com/generalhama27-oss/NigerSCHOOL/issues/new",
  );
  url.searchParams.set("title", "Demande de démonstration NigerSCHOOL");
  url.searchParams.set(
    "body",
    [
      "Bonjour, je souhaite organiser une démonstration de 45 minutes.",
      byId("cycle").value,
      byId("topic").value,
      "Merci de me répondre sur GitHub.",
    ].join("\n\n"),
  );
  location.assign(url.href);
};
