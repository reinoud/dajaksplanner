// Een cursus of training krijgt de categorie "opleidingen" voorgeselecteerd (ADR-016), als die in de
// keuzelijst staat en er nog niets gekozen is. De server controleert elke keuze bij het opslaan.
// Geen inline script (ADR-002).
(function () {
  const lijst = document.querySelector("select[data-opleidingen]");
  const soort = lijst && lijst.form && lijst.form.elements.soort;
  if (!soort) return;
  soort.addEventListener("change", function () {
    if (!["cursus_beginners", "cursus_gevorderden", "training"].includes(soort.value)) return;
    if (lijst.selectedOptions.length) return;
    for (const optie of lijst.options) if (optie.value === lijst.dataset.opleidingen) optie.selected = true;
  });
})();
