// Waarschuwingen tijdens het invullen (ADR-002, ADR-016): de server rekent, dit script toont de tekst
// in het veld met role="status". Zonder dit script of bij een fout blijft de tekst van na het verzenden.
// Geen inline script (ADR-002).
(function () {
  const blok = document.querySelector("[data-waarschuwingen]");
  const form = blok && blok.closest("form");
  if (!form || !window.fetch || !window.URLSearchParams) return;
  const VELDEN = ["soort", "variant", "datum", "einddatum", "begin", "eind"];
  let timer, lopend;

  async function ververs() {
    const vraag = new URLSearchParams();
    for (const naam of VELDEN) {
      const veld = form.elements[naam];
      if (veld && veld.value) vraag.set(naam, veld.value);
    }
    if (blok.dataset.id) vraag.set("id", blok.dataset.id);
    if (lopend) lopend.abort(); // een oud antwoord mag een nieuw niet overschrijven
    lopend = new AbortController();
    try {
      const r = await fetch(blok.dataset.url + "?" + vraag, { credentials: "same-origin", signal: lopend.signal });
      if (r.ok && !r.redirected) blok.innerHTML = await r.text(); // HTML van de eigen server, door Jinja ontsnapt; een redirect (verlopen sessie) is geen antwoord
    } catch (e) {
      // de bestaande tekst blijft staan, zonder melding
    }
  }

  function plan(e) {
    if (!VELDEN.includes(e.target.name)) return;
    clearTimeout(timer);
    timer = setTimeout(ververs, 300); // wacht even na het typen: niet elke toets een aanroep
  }
  form.addEventListener("input", plan);
  form.addEventListener("change", plan);
})();
