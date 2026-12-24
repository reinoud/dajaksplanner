// Passkey registreren en inloggen (ADR-001). Zonder dit script of zonder ondersteuning in de
// browser blijft het blok verborgen en werkt wachtwoord met code. Geen inline script (ADR-002).
(function () {
  const csrf = document.querySelector('meta[name="csrf-token"]');
  const blok = document.querySelector("[data-passkey]");
  if (!csrf || !blok || !window.PublicKeyCredential || !PublicKeyCredential.parseCreationOptionsFromJSON) return;
  blok.hidden = false;

  async function post(url, data) {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf.content },
      body: JSON.stringify(data || {}),
      credentials: "same-origin",
    });
    const body = await r.json().catch(() => ({}));
    // Een te oude inlog stuurt de server terug naar het inlogscherm (ADR-001).
    if (r.status === 401 && body.url) window.location.assign(body.url);
    if (!r.ok) throw new Error(body.fout || "Er ging iets mis. Probeer het opnieuw.");
    return body;
  }

  function toon(tekst) {
    const melding = document.getElementById("passkey-melding");
    const el = document.getElementById("passkey-fout");
    el.setAttribute("role", "alert"); // pas samen met de tekst, anders leest een schermlezer hem niet voor
    el.textContent = tekst;
    melding.hidden = false;
  }

  function koppel(knop, vraag) {
    knop.addEventListener("click", async () => {
      knop.disabled = true;
      document.getElementById("passkey-melding").hidden = true;
      try {
        const opties = await post(knop.dataset.opties);
        const credential = await vraag(opties);
        const antwoord = await post(knop.dataset.verifieer, credential.toJSON());
        window.location.assign(antwoord.url);
      } catch (e) {
        toon(e.name === "NotAllowedError" ? "Afgebroken of niet toegestaan." : e.message);
        knop.disabled = false;
      }
    });
  }

  document.querySelectorAll("[data-passkey-actie]").forEach((knop) => {
    if (knop.dataset.passkeyActie === "registreren") {
      koppel(knop, (o) => navigator.credentials.create({ publicKey: PublicKeyCredential.parseCreationOptionsFromJSON(o) }));
    } else {
      koppel(knop, (o) => navigator.credentials.get({ publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(o) }));
    }
  });
})();
