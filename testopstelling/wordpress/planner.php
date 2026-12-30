<?php
// Verzonnen evenementen voor het lezen door integratie-wordpress (ADR-012, M4-03): drie jaar, met één evenement vóór en
// één na het venster (1 januari vorig jaar tot 18 maanden vooruit), de categorieën clubtochten en toertochten, en een
// lege categorie. De titels zijn uniek; bestaat een titel al, dan wordt hij overgeslagen. Idempotent.
$categorieen = [
    'testcategorie' => 'Testcategorie',
    'clubtochten' => 'Clubtochten',
    'toertochten' => 'Toertochten',
    'lege-proefcategorie' => 'Lege proefcategorie',  // bewust zonder evenementen: hide_empty=0
];
foreach ($categorieen as $slug => $naam) {
    if (!term_exists($slug, 'tribe_events_cat')) {
        wp_insert_term($naam, 'tribe_events_cat', ['slug' => $slug]);
    }
}
$jaar = (int) date('Y');
$locatie = get_page_by_title('Testlocatie', OBJECT, 'tribe_venue');
$organisator = get_page_by_title('Testorganisator A', OBJECT, 'tribe_organizer');
$beschrijving = '<p>Een <strong>proef</strong> met &amp; en <a href="https://voorbeeld.invalid/">een verwijzing</a>.</p>';
$evenementen = [
    // titel, categorieën, begin, einde, hele dag, begintijd, eindtijd, beschrijving, met locatie en organisator
    ['Proeftocht vóór het venster', ['clubtochten'], ($jaar - 2) . '-06-15', ($jaar - 2) . '-06-15', false, '10:00', '12:00', '', false],
    ['🛶 🛶 Proeftocht & pauze', ['clubtochten', 'toertochten'], ($jaar - 1) . '-05-10', ($jaar - 1) . '-05-10', false, '10:00', '12:30', $beschrijving, true],
    ['Proefdag hele dag', ['testcategorie'], date('Y-m-d', strtotime('+200 days')), date('Y-m-d', strtotime('+201 days')), true, '', '', '', false],
    ['Proefles &amp; uitleg', ['testcategorie'], date('Y-m-d', strtotime('+240 days')), date('Y-m-d', strtotime('+240 days')), false, '19:30', '21:00', $beschrijving, true],
    ['Proeftocht na het venster', ['clubtochten'], date('Y-m-d', strtotime('+24 months')), date('Y-m-d', strtotime('+24 months')), false, '10:00', '12:00', '', false],
];
foreach ($evenementen as [$titel, $cats, $van, $tot, $heledag, $begin, $einde, $tekst, $met]) {
    if (get_page_by_title($titel, OBJECT, 'tribe_events')) {
        continue;
    }
    $velden = [
        'post_title' => $titel,
        'post_content' => $tekst,
        'post_status' => 'publish',
        'EventStartDate' => $van,
        'EventEndDate' => $tot,
        'EventTimezone' => 'Europe/Amsterdam',
    ];
    if ($heledag) {
        $velden['EventAllDay'] = 'yes';
    } else {
        $velden += [
            'EventStartHour' => substr($begin, 0, 2),
            'EventStartMinute' => substr($begin, 3, 2),
            'EventEndHour' => substr($einde, 0, 2),
            'EventEndMinute' => substr($einde, 3, 2),
        ];
    }
    if ($met) {
        $velden['EventVenueID'] = $locatie->ID;
        $velden['EventOrganizerID'] = [$organisator->ID];
    }
    $id = tribe_create_event($velden);
    if (!$id || is_wp_error($id)) {
        WP_CLI::error("$titel is niet aangemaakt");
    }
    wp_set_object_terms($id, $cats, 'tribe_events_cat');
    if ($met) {
        wp_set_object_terms($id, ['testtag'], 'post_tag');
    }
}
WP_CLI::success('Evenementen voor het lezen door integratie-wordpress');
