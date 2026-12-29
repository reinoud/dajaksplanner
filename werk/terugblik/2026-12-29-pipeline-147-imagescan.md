# Terugblik: pipeline, #147 wekelijkse imagescan (2026-12-29)

## Wat ging goed
De opdracht verwees naar de bestaande scanaanroep en waivercontrole, dus de job is een kopie met een matrix en `:latest`. Proeven op beide echte images en op een oud image waren snel te doen met Docker.

## Wat kon beter
De proef met een "oude digest" had geen digest. Ik moest zelf een vaste oude tag kiezen (`python:3.11.4-slim-bookworm`). De waivercontrole staat nu twee keer in de repository (images.yml en audit.yml).

## Wat deed je zelf goed
Het Trivy-aanroep zonder docker.sock: het image is openbaar, dus Trivy haalt het zelf op en de job heeft geen socket nodig. Een mislukte proef (fout in de verwijzing, exitcode 1) niet als geslaagde falende scan meegeteld.

## Wat heb je onderweg zelf verbeterd
`fail-fast: false` in de matrix, zodat een kwetsbaarheid in het ene image de scan van het andere niet afbreekt. Bijwerkdocumentatie wijst naar de bestaande paragrafen in plaats van stappen te herhalen.

## Wat kan structureel beter
Zet in de opdracht: "Noem bij een proef met een oud image een tag die niet meer verandert (bijvoorbeeld `python:3.11.4-slim-bookworm`), geen tag die doorschuift." Overweeg een composite action voor de waivercontrole zodra een derde plek hem nodig heeft.
