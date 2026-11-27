import csv
import io
import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.network import Station
from app.models.timetable import Train
from app.models.user import User
from app.schemas.network import MasterBulkImportResult
from app.services.audit import record_audit

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{2,24}$")
MASK_RE = re.compile(r"^[01]{7}$")
VALID_SERVICE_TYPES = {"express", "superfast", "passenger", "freight_study", "emu"}


def _parse_rows(raw_content: str, fmt: str) -> tuple[list[dict[str, Any]], list[str]]:
    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(raw_content))
        if not reader.fieldnames:
            return [], ["CSV file has no header row."]
        rows = list(reader)
        if not rows:
            return [], ["CSV file contains no data rows."]
        return rows, []

    if fmt == "json":
        try:
            payload = json.loads(raw_content)
        except json.JSONDecodeError as exc:
            return [], [f"Invalid JSON payload: {exc}"]
        if not isinstance(payload, list) or not payload:
            return [], ["JSON root must be a non-empty array of objects."]
        return payload, []

    return [], [f"Unsupported format '{fmt}'. Expected csv or json."]


def bulk_import_stations(
    db: Session,
    raw_content: str,
    fmt: str,
    dry_run: bool,
    default_provenance: str,
    actor: User | None,
) -> MasterBulkImportResult:
    rows, parse_errors = _parse_rows(raw_content, fmt)
    if parse_errors:
        return MasterBulkImportResult(
            dry_run=dry_run,
            entity_type="stations",
            created_count=0,
            updated_count=0,
            errors=parse_errors,
            warnings=[],
        )

    errors: list[str] = []
    warnings: list[str] = []
    parsed: list[dict[str, Any]] = []

    for idx, row in enumerate(rows, start=1):
        code = str(row.get("code") or "").strip().upper()
        name = str(row.get("name") or "").strip()
        if not CODE_RE.match(code):
            errors.append(f"Row {idx}: invalid station code '{code}'.")
            continue
        if len(name) < 2:
            errors.append(f"Row {idx} ({code}): station name must be at least 2 characters.")
            continue

        try:
            pf_count = int(row.get("platform_count") or 1)
            min_halt = int(row.get("default_min_halt_minutes") or 2)
            km = float(row.get("km_from_origin") or 0.0)
            lat_raw = row.get("latitude")
            lon_raw = row.get("longitude")
            lat = float(lat_raw) if lat_raw not in (None, "") else None
            lon = float(lon_raw) if lon_raw not in (None, "") else None
        except (TypeError, ValueError) as exc:
            errors.append(f"Row {idx} ({code}): numeric parse error ({exc}).")
            continue

        if not (1 <= pf_count <= 30):
            errors.append(f"Row {idx} ({code}): platform_count must be between 1 and 30.")
            continue
        if lat is not None and not (-90.0 <= lat <= 90.0):
            errors.append(f"Row {idx} ({code}): latitude {lat} out of range [-90, 90].")
            continue
        if lon is not None and not (-180.0 <= lon <= 180.0):
            errors.append(f"Row {idx} ({code}): longitude {lon} out of range [-180, 180].")
            continue

        prov = str(row.get("provenance") or default_provenance).strip() or default_provenance
        parsed.append(
            {
                "code": code,
                "name": name[:150],
                "zone_label": (str(row.get("zone_label") or "USER-IMPORT").strip() or "USER-IMPORT")[:64],
                "km_from_origin": km,
                "platform_count": pf_count,
                "default_min_halt_minutes": min_halt,
                "latitude": lat,
                "longitude": lon,
                "notes": (str(row.get("notes") or "").strip() or None),
                "provenance": prov[:120],
            }
        )

    existing_map = {s.code: s for s in db.query(Station).all()}
    created = sum(1 for item in parsed if item["code"] not in existing_map)
    updated = sum(1 for item in parsed if item["code"] in existing_map)

    if errors or dry_run:
        if not errors and dry_run:
            warnings.append("Dry-run succeeded. Re-submit with dry_run=false to persist stations.")
        return MasterBulkImportResult(
            dry_run=dry_run,
            entity_type="stations",
            created_count=created if not errors else 0,
            updated_count=updated if not errors else 0,
            errors=errors,
            warnings=warnings,
        )

    for item in parsed:
        stn = existing_map.get(item["code"])
        if stn:
            for k, v in item.items():
                if k != "code":
                    setattr(stn, k, v)
        else:
            stn = Station(**item)
            db.add(stn)
            existing_map[item["code"]] = stn

    record_audit(
        db,
        actor=actor,
        action="import",
        entity_type="station",
        entity_id="bulk",
        summary=f"Bulk imported {len(parsed)} stations ({created} created, {updated} updated) [provenance={default_provenance}]",
    )
    db.commit()

    return MasterBulkImportResult(
        dry_run=False,
        entity_type="stations",
        created_count=created,
        updated_count=updated,
        errors=[],
        warnings=warnings,
    )


def bulk_import_trains(
    db: Session,
    raw_content: str,
    fmt: str,
    dry_run: bool,
    default_provenance: str,
    actor: User | None,
) -> MasterBulkImportResult:
    rows, parse_errors = _parse_rows(raw_content, fmt)
    if parse_errors:
        return MasterBulkImportResult(
            dry_run=dry_run,
            entity_type="trains",
            created_count=0,
            updated_count=0,
            errors=parse_errors,
            warnings=[],
        )

    errors: list[str] = []
    warnings: list[str] = []
    parsed: list[dict[str, Any]] = []

    for idx, row in enumerate(rows, start=1):
        tno = str(row.get("train_number") or "").strip().upper()
        name = str(row.get("name") or "").strip()
        if not CODE_RE.match(tno):
            errors.append(f"Row {idx}: invalid train_number '{tno}'.")
            continue
        if len(name) < 2:
            errors.append(f"Row {idx} ({tno}): train name must be at least 2 characters.")
            continue

        stype = str(row.get("service_type") or "express").strip().lower()
        if stype not in VALID_SERVICE_TYPES:
            errors.append(f"Row {idx} ({tno}): invalid service_type '{stype}'.")
            continue

        mask = str(row.get("running_days_mask") or "1111111").strip()
        if not MASK_RE.match(mask) or mask == "0000000":
            errors.append(f"Row {idx} ({tno}): invalid running_days_mask '{mask}'.")
            continue

        prov = str(row.get("provenance") or default_provenance).strip() or default_provenance
        parsed.append(
            {
                "train_number": tno,
                "name": name[:150],
                "service_type": stype,
                "running_days_mask": mask,
                "default_rake_type": (str(row.get("default_rake_type") or "").strip()[:64] or None),
                "notes": (str(row.get("notes") or "").strip() or None),
                "provenance": prov[:120],
            }
        )

    existing_map = {t.train_number: t for t in db.query(Train).all()}
    created = sum(1 for item in parsed if item["train_number"] not in existing_map)
    updated = sum(1 for item in parsed if item["train_number"] in existing_map)

    if errors or dry_run:
        if not errors and dry_run:
            warnings.append("Dry-run succeeded. Re-submit with dry_run=false to persist trains.")
        return MasterBulkImportResult(
            dry_run=dry_run,
            entity_type="trains",
            created_count=created if not errors else 0,
            updated_count=updated if not errors else 0,
            errors=errors,
            warnings=warnings,
        )

    for item in parsed:
        tr = existing_map.get(item["train_number"])
        if tr:
            for k, v in item.items():
                if k != "train_number":
                    setattr(tr, k, v)
        else:
            tr = Train(**item)
            db.add(tr)
            existing_map[item["train_number"]] = tr

    record_audit(
        db,
        actor=actor,
        action="import",
        entity_type="train",
        entity_id="bulk",
        summary=f"Bulk imported {len(parsed)} trains ({created} created, {updated} updated) [provenance={default_provenance}]",
    )
    db.commit()

    return MasterBulkImportResult(
        dry_run=False,
        entity_type="trains",
        created_count=created,
        updated_count=updated,
        errors=[],
        warnings=warnings,
    )
