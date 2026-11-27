import csv
import io
import json
import re
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.network import Station
from app.models.timetable import ScheduleStop, TimetableVersion, Train, TrainSchedule
from app.models.user import User
from app.schemas.timetable import BulkImportResult
from app.services.audit import record_audit
from app.services.time_math import format_day_time, format_running_days
from app.services.validation import validate_timetable_version

HHMM_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
MASK_RE = re.compile(r"^[01]{7}$")


def export_version_to_csv(db: Session, version: TimetableVersion) -> str:
    stations: dict[int, Station] = {s.id: s for s in db.query(Station).all()}
    schedules = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == version.id)
        .all()
    )
    schedules.sort(key=lambda sc: sc.train.train_number)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "train_number",
            "train_name",
            "service_type",
            "running_days_mask",
            "stop_sequence",
            "station_code",
            "station_name",
            "arrival_time",
            "arrival_day_offset",
            "departure_time",
            "departure_day_offset",
            "platform_number",
            "min_halt_minutes",
            "is_technical_halt",
            "distance_km",
            "remarks",
        ]
    )

    for sched in schedules:
        for stop in sorted(sched.stops, key=lambda st: st.stop_sequence):
            stn = stations.get(stop.station_id)
            writer.writerow(
                [
                    sched.train.train_number,
                    sched.train.name,
                    sched.train.service_type,
                    sched.running_days_mask,
                    stop.stop_sequence,
                    stn.code if stn else "",
                    stn.name if stn else "",
                    stop.arrival_time or "",
                    stop.arrival_day_offset,
                    stop.departure_time or "",
                    stop.departure_day_offset,
                    stop.platform_number or "",
                    stop.min_halt_minutes,
                    "true" if stop.is_technical_halt else "false",
                    stop.distance_km,
                    stop.remarks or "",
                ]
            )

    return output.getvalue()


def _pdf_safe(text: str) -> str:
    cleaned = text.replace("\u2014", "-").replace("\u2013", "-").replace("\u2192", "->")
    return cleaned.encode("latin-1", errors="replace").decode("latin-1")


def export_version_to_pdf(db: Session, version: TimetableVersion) -> bytes:
    settings = get_settings()
    stations: dict[int, Station] = {s.id: s for s in db.query(Station).all()}
    schedules = (
        db.query(TrainSchedule)
        .options(joinedload(TrainSchedule.train), joinedload(TrainSchedule.stops))
        .filter(TrainSchedule.version_id == version.id)
        .all()
    )
    schedules.sort(key=lambda sc: sc.train.train_number)
    report = validate_timetable_version(db, version)

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(
        0,
        8,
        _pdf_safe(f"RailPlan Studio - Timetable Study Report: {version.version_code}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        6,
        _pdf_safe(f"Title: {version.title}   |   Status: {version.status.upper()}   |   Trains: {len(schedules)}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.set_fill_color(254, 243, 199)
    pdf.set_font("Helvetica", "B", 8)
    pdf.multi_cell(0, 5, _pdf_safe(f"DISCLAIMER: {settings.PLANNING_DISCLAIMER}"), border=1, fill=True)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(
        0,
        6,
        _pdf_safe(
            f"Planning Check Summary: Errors = {report.error_count} | Warnings = {report.warning_count} | "
            f"Status = {'PASS (Planning Rules)' if report.is_planning_valid else 'ERRORS DETECTED'}"
        ),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(2)

    col_widths = [14, 24, 52, 26, 26, 18, 16, 20, 65]
    headers = ["Seq", "Stn", "Station Name", "Arrival", "Departure", "PF", "Km", "MinHalt", "Remarks"]

    for sched in schedules:
        pdf.set_font("Helvetica", "B", 10)
        days_text = format_running_days(sched.running_days_mask)
        pdf.cell(
            0,
            7,
            _pdf_safe(
                f"Train {sched.train.train_number} - {sched.train.name} ({sched.train.service_type.upper()}) | Days: {days_text}"
            ),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(226, 232, 240)
        for idx, header in enumerate(headers):
            pdf.cell(col_widths[idx], 6, header, border=1, fill=True)
        pdf.ln()

        pdf.set_font("Helvetica", "", 8)
        for stop in sorted(sched.stops, key=lambda st: st.stop_sequence):
            stn = stations.get(stop.station_id)
            row = [
                str(stop.stop_sequence),
                stn.code if stn else str(stop.station_id),
                (stn.name if stn else "Unknown")[:28],
                format_day_time(stop.arrival_time, stop.arrival_day_offset),
                format_day_time(stop.departure_time, stop.departure_day_offset),
                stop.platform_number or "-",
                f"{stop.distance_km:.1f}",
                f"{stop.min_halt_minutes}m",
                (stop.remarks or "")[:36],
            ]
            for idx, val in enumerate(row):
                pdf.cell(col_widths[idx], 5.5, _pdf_safe(val), border=1)
            pdf.ln()
        pdf.ln(3)

    if report.issues:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(
            0,
            8,
            "Planning Check Findings (Non-Operational Study Warnings/Errors)",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.set_font("Helvetica", "", 8)
        for issue in report.issues[:80]:
            pdf.multi_cell(0, 5, _pdf_safe(f"[{issue.severity.upper()} | {issue.code}] {issue.message}"))

    raw = pdf.output()
    if isinstance(raw, bytearray):
        return bytes(raw)
    if isinstance(raw, str):
        return raw.encode("latin-1")
    return raw


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes", "y"}


def _parse_optional_time(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    return s


def bulk_import_schedules(
    db: Session,
    version: TimetableVersion,
    raw_content: str,
    fmt: str,
    dry_run: bool,
    actor: User | None,
) -> BulkImportResult:
    settings = get_settings()
    errors: list[str] = []
    warnings: list[str] = []

    stations_by_code: dict[str, Station] = {s.code.upper(): s for s in db.query(Station).all()}

    rows: list[dict[str, Any]] = []
    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(raw_content))
        if not reader.fieldnames:
            return BulkImportResult(
                dry_run=dry_run,
                imported_trains=0,
                imported_stops=0,
                errors=["CSV file has no header row."],
                warnings=[],
                disclaimer=settings.PLANNING_DISCLAIMER,
            )
        rows = list(reader)
    elif fmt == "json":
        try:
            payload = json.loads(raw_content)
        except json.JSONDecodeError as exc:
            return BulkImportResult(
                dry_run=dry_run,
                imported_trains=0,
                imported_stops=0,
                errors=[f"Invalid JSON payload: {exc}"],
                warnings=[],
                disclaimer=settings.PLANNING_DISCLAIMER,
            )
        if not isinstance(payload, list):
            return BulkImportResult(
                dry_run=dry_run,
                imported_trains=0,
                imported_stops=0,
                errors=["JSON root must be an array of train schedule objects."],
                warnings=[],
                disclaimer=settings.PLANNING_DISCLAIMER,
            )
        for train_obj in payload:
            stops = train_obj.get("stops", [])
            if not isinstance(stops, list) or len(stops) < 2:
                errors.append(f"Train {train_obj.get('train_number', '?')} must define at least 2 stops.")
                continue
            for st in stops:
                rows.append(
                    {
                        "train_number": train_obj.get("train_number", ""),
                        "train_name": train_obj.get("train_name", ""),
                        "service_type": train_obj.get("service_type", "express"),
                        "running_days_mask": train_obj.get("running_days_mask", "1111111"),
                        **st,
                    }
                )
    else:
        return BulkImportResult(
            dry_run=dry_run,
            imported_trains=0,
            imported_stops=0,
            errors=[f"Unsupported format: {fmt}"],
            warnings=[],
            disclaimer=settings.PLANNING_DISCLAIMER,
        )

    if not rows:
        errors.append("No schedule rows found to import.")

    grouped: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for idx, row in enumerate(rows, start=1):
        tno = str(row.get("train_number") or "").strip().upper()
        if not tno:
            errors.append(f"Row {idx}: missing train_number.")
            continue
        grouped.setdefault(tno, []).append((idx, row))

    parsed_trains: list[dict[str, Any]] = []
    total_stops = 0

    for tno, indexed_rows in grouped.items():
        first_row = indexed_rows[0][1]
        train_name = str(first_row.get("train_name") or f"Study Train {tno}").strip()
        service_type = str(first_row.get("service_type") or "express").strip().lower()
        if service_type not in {"express", "superfast", "passenger", "freight_study", "emu"}:
            errors.append(f"Train {tno}: invalid service_type '{service_type}'.")
            continue

        mask = str(first_row.get("running_days_mask") or "1111111").strip()
        if not MASK_RE.match(mask) or mask == "0000000":
            errors.append(f"Train {tno}: invalid running_days_mask '{mask}'. Expected 7-char 0/1 string.")
            continue

        if len(indexed_rows) < 2:
            errors.append(f"Train {tno}: requires at least 2 stops.")
            continue

        parsed_stops = []
        row_valid = True
        for row_num, r in indexed_rows:
            stn_code = str(r.get("station_code") or "").strip().upper()
            stn = stations_by_code.get(stn_code)
            if not stn:
                errors.append(f"Row {row_num} (Train {tno}): unknown station_code '{stn_code}'.")
                row_valid = False
                continue

            try:
                seq = int(r.get("stop_sequence", 0))
                arr_day = int(r.get("arrival_day_offset") or 0)
                dep_day = int(r.get("departure_day_offset") or 0)
                min_halt = int(r.get("min_halt_minutes") or stn.default_min_halt_minutes)
                dist_km = float(r.get("distance_km") or 0.0)
            except (TypeError, ValueError) as exc:
                errors.append(f"Row {row_num} (Train {tno}): numeric field error ({exc}).")
                row_valid = False
                continue

            arr_time = _parse_optional_time(r.get("arrival_time"))
            dep_time = _parse_optional_time(r.get("departure_time"))
            if arr_time and not HHMM_RE.match(arr_time):
                errors.append(f"Row {row_num} (Train {tno}): invalid arrival_time '{arr_time}'.")
                row_valid = False
                continue
            if dep_time and not HHMM_RE.match(dep_time):
                errors.append(f"Row {row_num} (Train {tno}): invalid departure_time '{dep_time}'.")
                row_valid = False
                continue

            parsed_stops.append(
                {
                    "stop_sequence": seq,
                    "station_id": stn.id,
                    "arrival_time": arr_time,
                    "arrival_day_offset": arr_day,
                    "departure_time": dep_time,
                    "departure_day_offset": dep_day,
                    "platform_number": (str(r.get("platform_number") or "").strip() or None),
                    "min_halt_minutes": min_halt,
                    "is_technical_halt": _parse_bool(r.get("is_technical_halt", False)),
                    "distance_km": dist_km,
                    "remarks": (str(r.get("remarks") or "").strip() or None),
                }
            )

        if row_valid:
            parsed_stops.sort(key=lambda s: s["stop_sequence"])
            total_stops += len(parsed_stops)
            parsed_trains.append(
                {
                    "train_number": tno,
                    "name": train_name,
                    "service_type": service_type,
                    "running_days_mask": mask,
                    "stops": parsed_stops,
                }
            )

    if errors or dry_run:
        if not errors and dry_run:
            warnings.append("Dry-run succeeded. Re-submit with dry_run=false to persist changes.")
        return BulkImportResult(
            dry_run=dry_run,
            imported_trains=len(parsed_trains) if not errors else 0,
            imported_stops=total_stops if not errors else 0,
            errors=errors,
            warnings=warnings,
            disclaimer=settings.PLANNING_DISCLAIMER,
        )

    for t_data in parsed_trains:
        train = db.query(Train).filter(Train.train_number == t_data["train_number"]).first()
        if not train:
            train = Train(
                train_number=t_data["train_number"],
                name=t_data["name"],
                service_type=t_data["service_type"],
                running_days_mask=t_data["running_days_mask"],
                provenance="USER_BULK_IMPORT",
            )
            db.add(train)
            db.flush()

        existing_sched = (
            db.query(TrainSchedule)
            .filter(TrainSchedule.version_id == version.id, TrainSchedule.train_id == train.id)
            .first()
        )
        if existing_sched:
            db.delete(existing_sched)
            db.flush()

        sched = TrainSchedule(
            version_id=version.id,
            train_id=train.id,
            running_days_mask=t_data["running_days_mask"],
            is_active=True,
            notes="Imported via bulk import",
        )
        db.add(sched)
        db.flush()

        for st in t_data["stops"]:
            db.add(ScheduleStop(train_schedule_id=sched.id, **st))

    record_audit(
        db,
        actor=actor,
        action="import",
        entity_type="timetable_version",
        entity_id=str(version.id),
        version_id=version.id,
        summary=f"Bulk imported {len(parsed_trains)} trains ({total_stops} stops) via {fmt.upper()}",
    )
    db.commit()

    return BulkImportResult(
        dry_run=False,
        imported_trains=len(parsed_trains),
        imported_stops=total_stops,
        errors=[],
        warnings=warnings,
        disclaimer=settings.PLANNING_DISCLAIMER,
    )
