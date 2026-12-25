// Partiju finanses: izvēlne nosaka, pēc kā kārto un kuru skaitli rāda telefonā.
(function () {
  "use strict";
  const table = document.getElementById("fnv1-table");
  if (!table) return;
  const rows = Array.from(table.querySelectorAll(".fnv1-row"));
  const rest = document.getElementById("fnv1-rest");
  const selected = new Set([table.dataset.sort]);

  function show() {
    const key = selected.values().next().value;
    const num = r => r.dataset[key] === "" ? -Infinity : Number(r.dataset[key]);
    table.dataset.sort = key;
    table.classList.remove("show-empty");
    rows.forEach(r => r.classList.toggle("is-empty", r.dataset[key] === ""));
    table.querySelectorAll(".fnv1-list").forEach(list => {
      list.append(...Array.from(list.children).sort((a, b) =>
        (num(b) > num(a)) - (num(b) < num(a)) || a.dataset.name.localeCompare(b.dataset.name, "lv")));
    });
    const n = rows.filter(r => r.classList.contains("is-empty")).length;
    rest.hidden = n === 0;
    rest.textContent = n % 10 === 1 && n % 100 !== 11
      ? "Vēl " + n + " partija bez šiem datiem" : "Vēl " + n + " partijas bez šiem datiem";
  }

  rest.addEventListener("click", () => {
    table.classList.add("show-empty");
    rest.hidden = true;
    table.querySelector(".fnv1-row.is-empty > summary").focus({ preventScroll: true });
  });
  window.atminaMultiSelect({ root: "fnv1-sort-select", selected: selected, single: true, onChange: show });
  show();
})();
