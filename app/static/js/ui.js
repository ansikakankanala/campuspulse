// Show or hide one password field.
for (const button of document.querySelectorAll("[data-toggle]")) {
  button.hidden = false;
  button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.toggle);
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide" : "Show";
    button.setAttribute("aria-pressed", show);
  });
}
// Loading state: stop double submits. "pageshow" restores the button after Back.
for (const form of document.querySelectorAll("form[data-loading]")) {
  const button = form.querySelector("[type=submit]");
  const label = button.value || button.textContent;
  const set = (busy) => {
    button.disabled = busy;
    button[button.tagName === "INPUT" ? "value" : "textContent"] = busy ? form.dataset.loading : label;
  };
  form.addEventListener("submit", () => set(true));
  window.addEventListener("pageshow", () => set(false));
}
// Study time: beat only while the tab is visible and was used in the last 3 minutes.
const study = document.querySelector("[data-study]");
if (study) {
  let used = Date.now();
  for (const name of ["keydown", "pointermove", "scroll", "click"])
    window.addEventListener(name, () => (used = Date.now()), {passive: true});
  const beat = () => {
    if (document.visibilityState === "visible" && Date.now() - used < 180000)
      fetch(`/study/pulse/${study.dataset.study}`, {method: "POST", headers: {"X-CSRFToken": study.dataset.token}});
  };
  beat();
  setInterval(beat, 30000);
}
// Mobile drawer and year-aware semester lists.
document.body.classList.add("js");
const burger = document.querySelector(".burger");
if (burger) burger.onclick = () => burger.setAttribute("aria-expanded", burger.parentElement.classList.toggle("open"));
for (const year of document.querySelectorAll("[data-year]")) {
  const semester = year.form.querySelector("[name=semester]");
  const limit = () => {
    for (const o of semester.options) o.hidden = o.disabled = Math.ceil(o.value / 2) != year.value;
    semester.value = 2 * year.value - 1;
  };
  year.addEventListener("change", limit);
  limit();
}
