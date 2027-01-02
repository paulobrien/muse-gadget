"use strict";
// Loaded in the head, before anything is drawn, so the page never flashes the wrong mode.
(() => {
  const system = matchMedia("(prefers-color-scheme: dark)");
  const read = () => {
    try {
      const saved = localStorage.getItem("theme");
      return ["light", "dark"].includes(saved) ? saved : "auto";
    } catch {
      return "auto"; // Storage may be unavailable. Keep following the device.
    }
  };
  let mode = read();
  const apply = () => {
    document.documentElement.classList.toggle("dark", mode === "dark" || (mode === "auto" && system.matches));
    for (const b of document.querySelectorAll("[data-mode]")) b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
  };
  apply();
  system.addEventListener("change", apply);
  addEventListener("storage", (e) => { if (e.key === "theme" || e.key === null) { mode = read(); apply(); } });
  addEventListener("DOMContentLoaded", () => {
    apply();
    for (const b of document.querySelectorAll("[data-mode]"))
      b.addEventListener("click", () => {
        mode = b.dataset.mode;
        try {
          if (mode === "auto") localStorage.removeItem("theme");
          else localStorage.setItem("theme", mode);
        } catch { /* The choice still lasts until the page is closed. */ }
        apply();
      });
  });
})();
