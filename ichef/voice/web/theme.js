// Apply the saved palette before the first paint.
(() => {
  const key = "ichef.appearance";
  const system = matchMedia("(prefers-color-scheme: dark)");
  let choice = "system";
  try {
    const saved = localStorage.getItem(key);
    if (["light", "dark"].includes(saved)) choice = saved;
  } catch { /* Storage is optional in private browsing. */ }
  function apply() {
    document.documentElement.dataset.theme = choice === "system"
      ? (system.matches ? "dark" : "light") : choice;
  }
  apply();
  system.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", () => {
    const group = document.getElementById("appearance");
    group.querySelector('input[value="' + choice + '"]').checked = true;
    group.onchange = event => {
      choice = event.target.value;
      apply();
      try { localStorage.setItem(key, choice); } catch { /* Session only. */ }
    };
  });
})();
