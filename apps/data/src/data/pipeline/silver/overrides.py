"""Corrections to single TBA records that no rule can find, each proven by other data.

Every entry holds the wrong value as well as the right one. It applies only while TBA
still has the wrong value, so it stops, with a warning, if TBA fixes the record.
"""

from datetime import date
from typing import Any

type Change = tuple[Any, Any]  # the wrong value, the right one

# From each team's city or postal code.
TEAMS: dict[str, dict[str, Change]] = {
    # The state is in the city column, and the country in the state's.
    "frc89": {
        "city": ("PA", None),
        "state_prov": ("USA", "Pennsylvania"),
        "country": (None, "USA"),
    },
    "frc264": {
        "city": ("MI", None),
        "state_prov": ("USA", "Michigan"),
        "country": (None, "USA"),
    },
    "frc715": {
        "city": ("NY", None),
        "state_prov": ("USA", "New York"),
        "country": (None, "USA"),
    },
    "frc2629": {"state_prov": ("OAX", "Querétaro")},
    "frc3064": {"state_prov": ("HA", "Tel-Aviv")},
    "frc3073": {"state_prov": ("TA", "HaMerkaz")},
    "frc4775": {"state_prov": ("Mexico", "Ciudad de México")},
    "frc5303": {"state_prov": ("46", "Henan")},
    "frc5456": {"state_prov": ("52", "Guangdong")},
    "frc10316": {"city": ("Gosnells, 6110", "Gosnells")},
}

# From each event's city, address or postal code.
EVENTS: dict[str, dict[str, Change]] = {
    "2006ca": {
        "city": (None, "Los Angeles"),
        "state_prov": (None, "California"),
        "country": (None, "USA"),
    },
    "2007az": {
        "city": (None, "Phoenix"),
        "state_prov": (None, "Arizona"),
        "country": (None, "USA"),
    },
    "2007br": {
        "city": (None, "Porto Alegre"),
        "state_prov": (None, "Rio Grande do Sul"),
        "country": (None, "Brazil"),
    },
    "2007ca": {
        "city": (None, "Los Angeles"),
        "state_prov": (None, "California"),
        "country": (None, "USA"),
    },
    "2007co": {
        "city": (None, "Denver"),
        "state_prov": (None, "Colorado"),
        "country": (None, "USA"),
    },
    "2007ct": {
        "city": (None, "Hartford"),
        "state_prov": (None, "Connecticut"),
        "country": (None, "USA"),
    },
    "2007fl": {
        "city": (None, "Orlando"),
        "state_prov": (None, "Florida"),
        "country": (None, "USA"),
    },
    "2009grl": {"city": ("Lansing2009", "Lansing")},
    "2013cmp": {"state_prov": ("St. Louis", "Missouri")},
    "2014cmp": {"state_prov": ("St. Louis", "Missouri")},
    # Duel Down Under, in Australia, matched to a Charlotte address.
    "2014audd": {
        "city": ("Charlotte", None),
        "state_prov": ("AU", None),
        "country": ("USA", "Australia"),
        "postal_code": ("28204", None),
        "address": ("Art Technology, 1315 E 4th St, Charlotte, NC 28204, USA", None),
    },
    "2014ohcmp": {"city": ("Ohio", None)},
    "2017aurb": {"state_prov": (None, "New South Wales")},
    "2017onsc": {"country": ("USA", "Canada"), "state_prov": ("ON", "Ontario")},
    "2019brnov": {"state_prov": ("XX", "Rio Grande do Sul")},
    "2019mxcm": {"state_prov": ("MEX", "Ciudad de México")},
    # The matches were on March 29 and 30.
    "2019nyli2": {
        "start_date": (date(2019, 3, 24), date(2019, 3, 29)),
        "end_date": (date(2019, 3, 27), date(2019, 3, 30)),
    },
    "2019tuank": {"state_prov": ("34", "Ankara")},
    "2020award": {
        "city": ("Awards", "Manchester"),
        "state_prov": ("MO", "New Hampshire"),
    },
    "2020gzrs": {"city": ("Guangdong", "Guangzhou")},
    "202121isr": {"country": ("Israel", "USA"), "state_prov": ("TA", "Texas")},
    "202121mex": {"state_prov": ("CMX", "Baja California")},
    "202121reg": {"state_prov": ("AL", "Alaska")},
    "2022isde1": {"state_prov": ("HA", "HaMerkaz")},
    "2022isde2": {"state_prov": ("HA", "HaMerkaz")},
    "2022isde3": {"state_prov": ("TA", "HaMerkaz")},
    "2022isde4": {"state_prov": ("TA", "HaMerkaz")},
    "2022isios": {"state_prov": ("Israel", "Haifa")},
    "2022oncne": {"country": ("USA", "Canada"), "state_prov": ("XX", "Ontario")},
    "2022onsc": {"country": ("USA", "Canada"), "state_prov": ("XX", "Ontario")},
    "2022onsc2": {"country": ("USA", "Canada"), "state_prov": ("XX", "Ontario")},
    "2022xxma2": {
        "country": ("USA", "Australia"),
        "state_prov": ("XX", "New South Wales"),
    },
    "2022xxmac": {
        "country": ("USA", "Australia"),
        "state_prov": ("XX", "New South Wales"),
    },
    "2022xxrio": {
        "country": ("USA", "Brazil"),
        "state_prov": ("XX", "Rio de Janeiro"),
    },
    "2023mexas": {"country": ("USA", "Mexico"), "state_prov": ("XX", "Nuevo León")},
    "2023oncne": {"country": ("USA", "Canada"), "state_prov": ("XX", "Ontario")},
    "2023onsc": {"country": ("USA", "Canada"), "state_prov": ("XX", "Ontario")},
    "2023onsc3": {"country": ("USA", "Canada"), "state_prov": ("XX", "Ontario")},
    "2023tacy": {"state_prov": ("Taiwan", "Chiayi")},
    "2023xxrio": {
        "country": ("USA", "Brazil"),
        "state_prov": ("XX", "Rio de Janeiro"),
    },
    "2024audd": {"state_prov": ("XX", "New South Wales")},
    "2024isios": {"country": ("USA", "Israel"), "state_prov": ("XX", "Haifa")},
    "2024isos2": {"country": ("USA", "Israel"), "state_prov": ("XX", "Haifa")},
    "2024tacy": {
        "country": ("USA", "Chinese Taipei"),
        "state_prov": ("XX", "Taipei Special Municipality"),
    },
    "2024xxcha": {"state_prov": ("XX", "Beijing")},
    "2024xxcui": {
        "city": ("Cuiabá - MT", "Cuiabá"),
        "state_prov": ("XX", "Mato Grosso"),
    },
    "2024xxmel": {"state_prov": ("XX", "Victoria")},
    "2025otist": {"state_prov": ("OTH", "Istanbul")},
    "2025tacy": {
        "country": ("XX", "Chinese Taipei"),
        "state_prov": ("Taiwan", "Taipei Special Municipality"),
    },
    "2026otsan": {"state_prov": ("OTH", "Hainan")},
}

# From each event's location. Arizona is not here, as it has a rule.
_TIMEZONES: dict[tuple[str | None, str], str] = {
    (None, "America/Chicago"): "2017ckw0 2017mnw0 2017mosc 2017msbbb 2017rsr 2025cisw1",
    (None, "America/Denver"): "2007co",
    (None, "America/Detroit"): "2017marc 2017mibb 2017migrg 2017nyfs 2017wmri",
    (None, "America/Indiana/Indianapolis"): "2017inrg 202121fin",
    (None, "America/Los_Angeles"): "2006ca 2007ca 2017capb 2017orbb",
    (None, "America/New_York"): (
        "2007ct 2007fl 2017bt 2017ctsc 2017ncth 2017ncth2 2017nhmm 2017njmm 2017nyrr"
        " 2017ohri 2017pagp 2017scriw 2017wowcmp"
    ),
    (None, "America/Sao_Paulo"): "2007br",
    (None, "America/Toronto"): "2017onsi",
    (None, "Asia/Jerusalem"): "2013ios 2019ios",
    (None, "Asia/Taipei"): "2020chta 2020taiw 2020taiw2",
    (None, "Australia/Sydney"): "2017audd 2017aurb",
    (None, "Europe/Istanbul"): "2022tuis3 2023tuhc 2023tuis 2023tuis2",
    ("America/Chicago", "America/Detroit"): "2026minor",
    ("America/Chicago", "America/Indiana/Indianapolis"): (
        "2013incm 2014inbp 2014incm 2016inbbb"
    ),
    ("America/Chicago", "America/New_York"): "2016gacol 2020gacol",
    ("America/Denver", "America/Monterrey"): "2026mxto",
    ("America/Mexico_City", "America/Hermosillo"): "2024mxpu",
    ("America/New_York", "Asia/Shanghai"): "2022zhha 2025xxsan 2026otsan",
    ("America/New_York", "Australia/Sydney"): "2014audd",
    ("America/New_York", "Europe/Istanbul"): "2025otist 2026trtra",
}
for change, keys in _TIMEZONES.items():
    for key in keys.split():
        EVENTS.setdefault(key, {})["timezone"] = change

# An empty copy of 2023gagai.
DROPPED_EVENTS = {"2023gagr"}

# Webcasts under the wrong type, or with the channel and file swapped.
WEBCASTS = {
    ("2018micmp", "dacast", "219328", "66716"): ("dacast", "66716", "219328"),
    ("2018miliv", "livestream", "66716", "461548"): ("dacast", "66716", "461548"),
}

# Days that an event's qualification schedule is early. The shift puts it on the event's
# dates, beside its playoffs.
EARLY_SCHEDULES = {"2019ios": 7, "2022isios": 364, "2022mttd": 364}

# Events with a schedule in local time stored as UTC. It has matches in the night.
LOCAL_SCHEDULES = {"2015mttd"}

# Events that ran in the night, or have a schedule that may be wrong, so starts at odd
# times are not a sign of a wrong clock.
UNCHECKED_CLOCKS = {"2022wvrox", "2022xxmac"}

# Matches entered twice: the copy, then the original.
COPIED_MATCHES = {
    "2007il_qm60": "2007il_qm56",
    "2007il_qm61": "2007il_qm57",
    "2007il_qm62": "2007il_qm58",
    "2007il_qm63": "2007il_qm59",
    "2024necmp_f1m4": "2024necmp_f1m1",  # the original's times are 4 hours early
}

# Matches that were not played, or not scored, but have 0-0. Others are real.
ZERO_SCORES = {
    "2006nh_qf2m3",
    "2006nh_qf4m3",
    "2006nh_sf1m3",
    "2006nh_sf2m3",
    "2006nh_f1m3",
    "2015bc_qm75",
    "2015bc_qm76",
    "2024isbas_qm1",
    "2024isbas_qm2",
    "2024isbas_qm3",
    "2024isbas_qm4",
    "2024isbas_qm5",
}

# Breakdowns that are nearly all zeros, for scores from 69 to 161.
STUB_BREAKDOWNS = {"2023ctgb_sf1m1", "2023ctgb_sf2m1", "2023ctgb_sf3m1"}

# Events with red and blue swapped in every playoff lineup: the losers of each match play
# on, and win the event. Each has a match, and a team that is on its red alliance if so.
SWAPPED_PLAYOFFS = {"2005ga": ("2005ga_qf1m1", "frc801")}

# Alliances with the wrong teams, from the bracket and the winner and finalist awards.
# `SWAPPED_PLAYOFFS` applies first.
LINEUPS: dict[tuple[str, str], Change] = {
    ("2005ct_f1m1", "blue"): ("20 173 230", "69 126 1071"),
    ("2005ct_f1m2", "blue"): ("20 173 230", "69 126 1071"),
    ("2005ct_sf2m3", "red"): ("20 173 230", "69 126 1071"),
    ("2005ct_sf2m3", "blue"): ("20 173 230", "178 809 999"),
    ("2005fl_f1m1", "blue"): ("233 179 1592", "1251 845 1270"),
    ("2005fl_f1m2", "blue"): ("233 179 1592", "1251 845 1270"),
    ("2005fl_sf2m3", "red"): ("233 179 1592", "1251 845 1270"),
    ("2005fl_sf2m3", "blue"): ("233 179 1592", "1649 312 710"),
    ("2005ga_f1m1", "red"): ("801 281 1261", "832 1648 1102"),
    ("2005gl_f1m1", "blue"): ("1023 322 308", "66 67 68"),
    ("2005gl_f1m2", "blue"): ("1023 322 308", "66 67 68"),
    ("2017crc_qf3m1", "blue"): ("5522 9047 9047", "5522 9047 9013"),
}

# Picks that never played for the alliance, and the teams that did.
PICKS: dict[tuple[str, int], Change] = {
    ("2003cur", 6): ("frc260", "frc269"),
    ("2003gal", 7): ("frc3", "frc33"),
    ("2004gal", 4): ("frc858", "frc852"),
    ("2005gal", 5): ("frc204", "frc203"),
    ("2009arc", 3): ("frc348", "frc548"),
    ("2010la", 1): ("frc256", "frc2556"),
    ("2010mi", 4): ("frc394", "frc397"),
    ("2010oc", 4): ("frc2150", "frc1250"),
    ("2011ca", 7): ("frc2619", "frc2919"),
    ("2011ga", 6): ("frc2665", "frc2655"),
    ("2011hi", 2): ("frc2499", "frc2439"),
    ("2011il", 8): ("frc2410", "frc2041"),
    ("2011li", 3): ("frc547", "frc527"),
    ("2011nv", 4): ("frc1485", "frc2485"),
    ("2012md", 6): ("frc499", "frc449"),
    ("2012migl", 5): ("frc4352", "frc3452"),
    ("2012mn", 1): ("frc3081", "frc3018"),
    ("2012tn", 3): ("frc4262", "frc4264"),
    ("2013casd", 3): ("frc2486", "frc2485"),
    ("2013flor", 4): ("frc2382", "frc2383"),
    ("2013ncre", 3): ("frc1655", "frc2655"),
    ("2013pahat", 2): ("frc3947", "frc3974"),
    ("2013txda", 2): ("frc2931", "frc2936"),
    ("2013wimi", 1): ("frc3962", "frc3692"),
    ("2014miesc", 2): ("frc3322", "frc2851"),
    ("2014misou", 6): ("frc2048", "frc1701"),
    ("2014nyli", 1): ("frc204", "frc2487"),
    ("2014nyli", 2): ("frc2872", "frc514"),
    ("2014nyli", 3): ("frc1156", "frc263"),
    ("2014nyli", 6): ("frc263", "frc1156"),
    ("2014nyli", 7): ("frc514", "frc2872"),
    ("2014nyli", 8): ("frc2487", "frc204"),
    ("2015micmp", 16): ("frc3542", "frc3452"),
    ("2015txri", 6): ("frc3735", "frc2585"),
}

# District points that TBA gave by the wrong picks in `PICKS`: to a team that was not at
# the event, or to no team. By event and team, with only the columns that change, or None
# to drop the row. Two rows took the place of the team's real second event.
DISTRICT_POINTS: dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any] | None]] = {
    ("2010mi", "frc397"): ({"alliance_points": 0}, {"alliance_points": 13}),
    ("2010oc", "frc1250"): ({"alliance_points": 0}, {"alliance_points": 13}),
    ("2012migl", "frc3452"): ({"alliance_points": 0}, {"alliance_points": 12}),
    ("2013pahat", "frc3974"): ({"alliance_points": 0}, {"alliance_points": 15}),
    ("2014miesc", "frc2851"): ({"alliance_points": 0}, {"alliance_points": 15}),
    ("2014miesc", "frc3322"): (
        {"qual_points": 0, "alliance_points": 15, "elim_points": 0, "award_points": 0},
        {
            "event_key": "2014miliv",
            "qual_points": 19,
            "alliance_points": 15,
            "elim_points": 10,
            "award_points": 5,
        },
    ),
    ("2014misou", "frc1701"): ({"alliance_points": 0}, {"alliance_points": 6}),
    ("2014misou", "frc2048"): (
        {"qual_points": 0, "alliance_points": 6, "elim_points": 0, "award_points": 0},
        {"event_key": "2014miliv", "qual_points": 8, "alliance_points": 0},
    ),
    ("2015micmp", "frc3452"): ({"alliance_points": 0}, {"alliance_points": 24}),
    ("2015micmp", "frc3542"): ({"qual_points": 0, "alliance_points": 24}, None),
}
