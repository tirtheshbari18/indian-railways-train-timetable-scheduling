from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models.railway_info import DataSource, RailwayDivision, RailwayZone, TrainCategory

IR_ZONES: list[tuple[str, str, str, str, list[tuple[str, str, str]]]] = [
    ("CR", "Central Railway", "Mumbai CSMT", "#dc2626", [("BB", "Mumbai", "Mumbai CSMT"), ("BSL", "Bhusawal", "Bhusawal"), ("NGP", "Nagpur", "Nagpur"), ("PA", "Pune", "Pune"), ("SUR", "Solapur", "Solapur")]),
    ("WR", "Western Railway", "Mumbai Churchgate", "#2563eb", [("BCT", "Mumbai Central", "Mumbai"), ("BRC", "Vadodara", "Vadodara"), ("ADI", "Ahmedabad", "Ahmedabad"), ("RTM", "Ratlam", "Ratlam"), ("RJT", "Rajkot", "Rajkot"), ("BVP", "Bhavnagar", "Bhavnagar")]),
    ("NR", "Northern Railway", "New Delhi", "#059669", [("DLI", "Delhi", "New Delhi"), ("UMB", "Ambala", "Ambala"), ("FZR", "Firozpur", "Firozpur"), ("LKO", "Lucknow", "Lucknow"), ("MB", "Moradabad", "Moradabad"), ("JAT", "Jammu", "Jammu")]),
    ("SR", "Southern Railway", "Chennai", "#d97706", [("MAS", "Chennai", "Chennai"), ("MDU", "Madurai", "Madurai"), ("SA", "Salem", "Salem"), ("TPJ", "Tiruchchirappalli", "Tiruchchirappalli"), ("TVC", "Thiruvananthapuram", "Thiruvananthapuram"), ("PGT", "Palakkad", "Palakkad")]),
    ("ER", "Eastern Railway", "Kolkata", "#7c3aed", [("HWH", "Howrah", "Howrah"), ("SDAH", "Sealdah", "Kolkata"), ("ASN", "Asansol", "Asansol"), ("MLDT", "Malda", "Malda")]),
    ("SER", "South Eastern Railway", "Kolkata", "#0891b2", [("KGP", "Kharagpur", "Kharagpur"), ("ADA", "Adra", "Adra"), ("CKP", "Chakradharpur", "Chakradharpur"), ("RNC", "Ranchi", "Ranchi")]),
    ("SCR", "South Central Railway", "Secunderabad", "#db2777", [("SC", "Secunderabad", "Secunderabad"), ("HYB", "Hyderabad", "Hyderabad"), ("BZA", "Vijayawada", "Vijayawada"), ("GNT", "Guntur", "Guntur"), ("GTL", "Guntakal", "Guntakal"), ("NED", "Nanded", "Nanded")]),
    ("NCR", "North Central Railway", "Prayagraj", "#4f46e5", [("PRYJ", "Prayagraj", "Prayagraj"), ("AGC", "Agra", "Agra"), ("JHS", "Jhansi", "Jhansi")]),
    ("NER", "North Eastern Railway", "Gorakhpur", "#16a34a", [("LJN", "Lucknow NE", "Lucknow"), ("IZN", "Izzatnagar", "Bareilly"), ("BSB", "Varanasi", "Varanasi")]),
    ("NFR", "Northeast Frontier Railway", "Maligaon (Guwahati)", "#0d9488", [("KIR", "Katihar", "Katihar"), ("APDJ", "Alipurduar", "Alipurduar"), ("LMG", "Lumding", "Lumding"), ("RNY", "Rangiya", "Rangiya"), ("TSK", "Tinsukia", "Tinsukia")]),
    ("ECR", "East Central Railway", "Hajipur", "#ea580c", [("DNR", "Danapur", "Danapur"), ("DHN", "Dhanbad", "Dhanbad"), ("DDU", "Pt. Deen Dayal Upadhyaya", "Mughalsarai"), ("SPJ", "Samastipur", "Samastipur"), ("SEE", "Sonpur", "Sonpur")]),
    ("ECoR", "East Coast Railway", "Bhubaneswar", "#0284c7", [("KUR", "Khurda Road", "Khurda"), ("SBP", "Sambalpur", "Sambalpur"), ("WAT", "Waltair", "Visakhapatnam")]),
    ("SWR", "South Western Railway", "Hubballi", "#9333ea", [("SBC", "Bengaluru", "Bengaluru"), ("MYS", "Mysuru", "Mysuru"), ("UBL", "Hubballi", "Hubballi")]),
    ("WCR", "West Central Railway", "Jabalpur", "#65a30d", [("JBP", "Jabalpur", "Jabalpur"), ("BPL", "Bhopal", "Bhopal"), ("KOTA", "Kota", "Kota")]),
    ("NWR", "North Western Railway", "Jaipur", "#ca8a04", [("JP", "Jaipur", "Jaipur"), ("AII", "Ajmer", "Ajmer"), ("BKN", "Bikaner", "Bikaner"), ("JU", "Jodhpur", "Jodhpur")]),
    ("SECR", "South East Central Railway", "Bilaspur", "#e11d48", [("BSP", "Bilaspur", "Bilaspur"), ("R", "Raipur", "Raipur"), ("NGP-SECR", "Nagpur SECR", "Nagpur")]),
    ("MRK", "Metro Railway Kolkata", "Kolkata", "#475569", [("KMR", "Kolkata Metro", "Kolkata")]),
    ("SCoR", "South Coast Railway (Announced Zone)", "Visakhapatnam", "#0369a1", []),
    ("KRCL", "Konkan Railway Corporation Ltd.", "Navi Mumbai", "#15803d", [("RN", "Ratnagiri", "Ratnagiri"), ("KAWR", "Karwar", "Karwar")]),
]

IR_TRAIN_CATEGORIES: list[tuple[str, str, str]] = [
    ("SF", "Superfast Express (SF)", "superfast_express"),
    ("EXP", "Express", "superfast_express"),
    ("MAIL", "Mail Express", "superfast_express"),
    ("PEXP", "Passenger Express", "superfast_express"),
    ("IC", "Intercity Express", "superfast_express"),
    ("ICSF", "Intercity Superfast", "superfast_express"),
    ("DAY", "Day Express", "superfast_express"),
    ("OVN", "Overnight Express", "superfast_express"),
    ("JS", "Jan Shatabdi", "superfast_express"),
    ("SHT", "Shatabdi", "superfast_express"),
    ("RAJ", "Rajdhani", "superfast_express"),
    ("DUR", "Duronto", "superfast_express"),
    ("GR", "Garib Rath", "superfast_express"),
    ("HUM", "Humsafar", "superfast_express"),
    ("TEJ", "Tejas", "superfast_express"),
    ("VB", "Vande Bharat", "superfast_express"),
    ("AB", "Amrit Bharat", "superfast_express"),
    ("ANT", "Antyodaya", "superfast_express"),
    ("SK", "Sampark Kranti", "superfast_express"),
    ("YUVA", "Yuva Express", "superfast_express"),
    ("DD", "Double Decker", "superfast_express"),
    ("OTHER_EXP", "Other Recognized Express", "superfast_express"),
    ("EMU", "EMU", "local_suburban"),
    ("MEMU", "MEMU", "local_suburban"),
    ("DEMU", "DEMU", "local_suburban"),
    ("DMU", "DMU", "local_suburban"),
    ("LOC", "Local", "local_suburban"),
    ("SUB", "Suburban", "local_suburban"),
    ("MLOC", "Mainline Local", "local_suburban"),
    ("FLOC", "Fast Local", "local_suburban"),
    ("SLOC", "Slow Local", "local_suburban"),
    ("ACLOC", "AC Local", "local_suburban"),
    ("PASS", "Passenger", "local_suburban"),
    ("ORD_PASS", "Ordinary Passenger", "local_suburban"),
    ("SPL", "Special Train", "special_services"),
    ("FEST_SPL", "Festival Special", "special_services"),
    ("HOLI_SPL", "Holi Special", "special_services"),
    ("DIW_SPL", "Diwali Special", "special_services"),
    ("SUM_SPL", "Summer Special", "special_services"),
    ("WIN_SPL", "Winter Special", "special_services"),
    ("HOL_SPL", "Holiday Special", "special_services"),
    ("EXAM_SPL", "Examination Special", "special_services"),
    ("PIL_SPL", "Pilgrim Special", "special_services"),
    ("SEA_SPL", "Seasonal Special", "special_services"),
    ("ADD_SPL", "Additional Special Service", "special_services"),
]


def ensure_ir_reference_data(db: Session) -> None:
    """Seed official IR Zones/Divisions structure, Train Categories, and Data Source Registry idempotently."""
    existing_zones = {z.code: z for z in db.query(RailwayZone).all()}
    for code, name, hq, color, divs in IR_ZONES:
        zone = existing_zones.get(code)
        if not zone:
            zone = RailwayZone(
                code=code,
                name=name,
                headquarters=hq,
                color_hex=color,
                provenance="OFFICIAL_IR_ORG_STRUCTURE",
            )
            db.add(zone)
            db.flush()
            existing_zones[code] = zone
        existing_divs = {d.code for d in zone.divisions}
        for dcode, dname, dhq in divs:
            if dcode not in existing_divs:
                db.add(RailwayDivision(zone_id=zone.id, code=dcode, name=dname, headquarters=dhq))

    existing_cats = {c.code for c in db.query(TrainCategory).all()}
    for ccode, cname, grp in IR_TRAIN_CATEGORIES:
        if ccode not in existing_cats:
            db.add(TrainCategory(code=ccode, name=cname, group_name=grp))

    default_sources = [
        (
            "OpenStreetMap & OpenRailwayMap",
            "open_osm",
            "live-tiles",
            "ODbL 1.0 (OSM) / CC-BY-SA 2.0 (OpenRailwayMap)",
            "Provides real railway track geometry, electrification, max speed, signals, and gauge tile layers.",
            0,
            "verified",
        ),
        (
            "Official Indian Railways Zones & Divisions Reference",
            "official_ir",
            "2026.1",
            "Public Official Organizational Reference",
            "19 railway zones/units and divisions structure.",
            len(IR_ZONES),
            "verified",
        ),
        (
            "Synthetic Study Corridor (Demo Seed)",
            "synthetic_demo",
            "1.0.0",
            "Internal Demo / Study Exercise Only",
            "Synthetic stations SIM-A..SIM-E and study trains 90101..90310 for timetable validation demos.",
            5,
            "synthetic",
        ),
        (
            "CRIS / NTES Live Running Provider Adapter",
            "cris_ntes",
            "unconfigured",
            "Requires Authorized CRIS/NTES Credentials",
            "Adapter slot for official live train running & platform confirmation feeds; currently unconfigured.",
            0,
            "not_configured",
        ),
    ]
    existing_sources = {s.name for s in db.query(DataSource).all()}
    for name, ptype, ver, lic, notes, cnt, status in default_sources:
        if name not in existing_sources:
            db.add(
                DataSource(
                    name=name,
                    provider_type=ptype,
                    dataset_version=ver,
                    license_info=lic,
                    coverage_notes=notes,
                    record_count=cnt,
                    validation_status=status,
                    last_synced_at=datetime.now(UTC) if status in {"verified", "synthetic"} else None,
                )
            )

    db.commit()
