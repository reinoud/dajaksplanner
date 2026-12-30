<?php
// Verzonnen keuzes voor de proeven van ADR-012: een categorie, een tag, een locatie en een organisator. Idempotent.
foreach (['tribe_events_cat' => ['testcategorie', 'Testcategorie'], 'post_tag' => ['testtag', 'Testtag']] as $taxonomie => [$slug, $naam]) {
    if (!term_exists($slug, $taxonomie)) {
        wp_insert_term($naam, $taxonomie, ['slug' => $slug]);
    }
}
if (!get_page_by_title('Testlocatie', OBJECT, 'tribe_venue')) {
    tribe_create_venue(['Venue' => 'Testlocatie', 'City' => 'Teststad', 'Country' => 'Nederland']);
}
if (!get_page_by_title('Testorganisator A', OBJECT, 'tribe_organizer')) {
    tribe_create_organizer(['Organizer' => 'Testorganisator A']);
}
WP_CLI::success('Keuzes bestaan');
