<?php
// Verzonnen evenementen voor de testopstelling, in de categorieën van ADR-017 en één andere. Datums tellen vanaf vandaag,
// zodat ze binnen de 18 maanden vallen die de integratiecontainer leest. Draait één keer: bestaan er al, dan niets.
$categorieen = [
    'festival' => 'Festival',
    'braderie-en-jaarmarkt' => 'Braderie en jaarmarkt',  // bewust leeg (criterium 4)
    'dorpsfeest' => 'Dorpsfeest',
    'muziek' => 'Muziek',  // leest de container niet
];
foreach ($categorieen as $slug => $naam) {
    if (!term_exists($slug, 'tribe_events_cat')) {
        wp_insert_term($naam, 'tribe_events_cat', ['slug' => $slug]);
    }
}
if (wp_count_posts('tribe_events')->publish > 0) {
    WP_CLI::success('Evenementen bestaan al');
    return;
}
$dag = fn($dagen) => date('Y-m-d', strtotime("+$dagen days"));
$evenementen = [
    // titel, categorieën, begin, einde, hele dag, begintijd, eindtijd
    ['Proeffestival & markt', ['festival'], 60, 60, true, '', ''],
    ['Proefpop', ['festival', 'dorpsfeest'], 90, 91, true, '', ''],  // in twee categorieën
    ['Proefdorp', ['dorpsfeest'], 120, 120, false, '14:00:00', '23:30:00'],
    ['Nachtproef', ['dorpsfeest'], 150, 151, false, '22:00:00', '01:00:00'],  // eindigt na middernacht
    ['Muziekproef', ['muziek'], 30, 30, false, '20:00:00', '22:00:00'],
];
foreach ($evenementen as [$titel, $cats, $van, $tot, $heledag, $begin, $einde]) {
    $velden = [
        'post_title' => $titel,
        'post_status' => 'publish',
        'EventStartDate' => $dag($van),
        'EventEndDate' => $dag($tot),
        'EventTimezone' => 'Europe/Amsterdam',
    ];
    if ($heledag) {
        $velden['EventAllDay'] = 'yes';  // met lege uren maakt The Events Calendar het evenement niet aan
    } else {
        $velden += [
            'EventStartHour' => substr($begin, 0, 2),
            'EventStartMinute' => substr($begin, 3, 2),
            'EventEndHour' => substr($einde, 0, 2),
            'EventEndMinute' => substr($einde, 3, 2),
        ];
    }
    $id = tribe_create_event($velden);
    if (!$id || is_wp_error($id)) {
        WP_CLI::error("$titel is niet aangemaakt");
    }
    wp_set_object_terms($id, $cats, 'tribe_events_cat');
}
WP_CLI::success(count($evenementen) . ' verzonnen evenementen');
