"""Strict synthetic intake, deterministic deduplication and aggregate reporting."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import json
import math
import re
from pathlib import Path

UNKNOWN = "unknown"
MAX_BYTES = 2 * 1024 * 1024
MAX_HITS = 5000
MAX_MOVEMENTS = 500
RECORD_ID = re.compile(r"SYNTHETIC-RECORD-[0-9]{1,6}")
CASE_ID = re.compile(r"SYNTHETIC-CASE-[0-9]{1,6}")
TRIBUNAL = re.compile(r"[A-Z][A-Z0-9]{1,11}")
SOURCE_KEYS = {"id", "numeroProcesso", "tribunal", "classe", "dataAjuizamento", "movimentos", "nivelSigilo"}
FIXTURE_WARNING = "Synthetic sample only; not CNJ data, not representative, not a deadline or legal assessment."


class InputError(ValueError):
    """Safe, non-identifying validation failure."""


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InputError("Duplicate JSON object key.")
        obj[key] = value
    return obj


def _nonfinite(_value):
    raise InputError("Non-finite JSON number.")


def _finite_float(value):
    # JSON com expoente muito grande pode virar infinito sem passar por parse_constant.
    number = float(value)
    if not math.isfinite(number):
        return _nonfinite(value)
    return number


def load_fixture(path):
    with Path(path).open("rb") as file:
        raw = file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise InputError("Fixture exceeds the 2 MiB limit.")
    try:
        data = json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite,
                          parse_float=_finite_float)
    except InputError:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise InputError("Invalid fixture JSON.") from exc
    return data, hashlib.sha256(raw).hexdigest()


def parsed_date(value):
    """Return UTC date; date-only inputs are treated as calendar dates.

    Naive or malformed timestamps are unknown rather than assigned a timezone.
    """
    if not isinstance(value, str):
        return None
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return date.fromisoformat(value)
        if "T" not in value:
            return None
        # datetime permite normalizar minutos/segundos inválidos do offset;
        # rejeite-os antes de converter para UTC e atribuir o mês do evento.
        offset = re.search(r"[+-]([0-9]{2})(?::?([0-9]{2}))?(?::?([0-9]{2})(?:[.,][0-9]+)?)?$",
                           value.split("T", 1)[1])
        if offset:
            hours, minutes, seconds = (int(part or 0) for part in offset.groups())
            if hours > 23 or minutes > 59 or seconds > 59:
                return None
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if instant.tzinfo is None:
            return None
        return instant.astimezone(timezone.utc).date()
    except (ValueError, OverflowError):
        return None


def is_synthetic(hit):
    """Validate the identity and reject fields beyond the study fixture schema."""
    if not isinstance(hit, dict) or not isinstance(hit.get("_id"), str) or not RECORD_ID.fullmatch(hit["_id"]):
        return False
    source = hit.get("_source")
    if not isinstance(source, dict) or set(source) - SOURCE_KEYS:
        return False
    return (source.get("id") == hit["_id"] and
            isinstance(source.get("numeroProcesso"), str) and CASE_ID.fullmatch(source["numeroProcesso"]) is not None and
            type(source.get("nivelSigilo")) is int and source["nivelSigilo"] == 0)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def rows(counter, dimension):
    return [{dimension: key, "count": count} for key, count in sorted(counter.items())]


def analyze(data, digest):
    if not isinstance(data, dict) or data.get("synthetic_fixture") is not True:
        raise InputError("Only explicitly marked synthetic fixtures are accepted.")
    envelope = data.get("hits")
    if not isinstance(envelope, dict) or not isinstance(envelope.get("hits"), list):
        raise InputError("Expected an Elasticsearch-shaped hits.hits array.")
    hits = envelope["hits"]
    if len(hits) > MAX_HITS:
        raise InputError("Too many fixture hit records.")
    quality = Counter({
        "received_hits": len(hits), "invalid_hits": 0, "duplicate_hits": 0,
        "conflicting_record_ids": 0, "conflicting_hits_excluded": 0,
        "accepted_unique_records": 0, "unknown_tribunal": 0, "unknown_class": 0,
        "unknown_filing_year": 0, "records_without_valid_movement_list": 0,
        "invalid_movement_items": 0, "duplicate_movement_items": 0,
        "unknown_movement_month": 0, "accepted_movements": 0,
    })
    # Agrupe por ID e descarte os ambíguos, sem escolher arbitrariamente um registro.
    groups = {}
    for hit in hits:
        if not is_synthetic(hit):
            quality["invalid_hits"] += 1
            continue
        groups.setdefault(hit["_id"], []).append(hit["_source"])

    tribunal_counts, class_counts, year_counts, cross, months = (Counter() for _ in range(5))
    for group in groups.values():
        signatures = {canonical(source) for source in group}
        if len(signatures) > 1:
            quality["conflicting_record_ids"] += 1
            quality["conflicting_hits_excluded"] += len(group)
            continue
        quality["duplicate_hits"] += len(group) - 1
        quality["accepted_unique_records"] += 1
        source = group[0]
        tribunal = source.get("tribunal")
        if not isinstance(tribunal, str) or not TRIBUNAL.fullmatch(tribunal):
            tribunal = UNKNOWN
            quality["unknown_tribunal"] += 1
        clazz = source.get("classe")
        # Agregue códigos na faixa fictícia definida pelo projeto; os rótulos não são exportados.
        code = clazz.get("codigo") if isinstance(clazz, dict) and not set(clazz) - {"codigo", "nome"} else None
        if type(code) is not int or not 900000 <= code <= 999999:
            class_code = UNKNOWN
            quality["unknown_class"] += 1
        else:
            class_code = str(code)
        filed = parsed_date(source.get("dataAjuizamento"))
        if filed is None:
            year = UNKNOWN
            quality["unknown_filing_year"] += 1
        else:
            year = str(filed.year).zfill(4)
        tribunal_counts[tribunal] += 1
        class_counts[class_code] += 1
        year_counts[year] += 1
        cross[(tribunal, class_code, year)] += 1

        movements = source.get("movimentos")
        if not isinstance(movements, list) or len(movements) > MAX_MOVEMENTS:
            quality["records_without_valid_movement_list"] += 1
            continue
        seen_movements = set()
        for movement in movements:
            # Este subconjunto admite apenas três campos documentados; não exponha valores da origem.
            if not isinstance(movement, dict) or set(movement) - {"codigo", "nome", "dataHora"}:
                quality["invalid_movement_items"] += 1
                continue
            code = movement.get("codigo")
            if type(code) is not int or not 900000 <= code <= 999999:
                quality["invalid_movement_items"] += 1
                continue
            key = canonical(movement)
            if key in seen_movements:
                quality["duplicate_movement_items"] += 1
                continue
            seen_movements.add(key)
            quality["accepted_movements"] += 1
            when = parsed_date(movement.get("dataHora"))
            if when is None:
                month = UNKNOWN
                quality["unknown_movement_month"] += 1
            else:
                month = f"{when.year:04d}-{when.month:02d}"
            months[month] += 1

    reported = envelope.get("total")
    if not (isinstance(reported, dict) and type(reported.get("value")) is int and
            reported["value"] >= 0 and reported.get("relation") in ("eq", "gte")):
        reported = None
    else:
        reported = {"value": reported["value"], "relation": reported["relation"]}
    return {
        "schema_version": 1, "warning": FIXTURE_WARNING, "input_sha256": digest,
        "reported_total": reported, "response_timed_out": data.get("timed_out") if type(data.get("timed_out")) is bool else None,
        "scope": "received hits only; not a complete dataset or an estimate",
        "counting_unit": "distinct non-conflicting synthetic record IDs, not unique legal proceedings",
        "quality": dict(quality),
        "by_tribunal": rows(tribunal_counts, "tribunal"),
        "by_class": rows(class_counts, "class_code"),
        "by_filing_year": rows(year_counts, "filing_year"),
        "by_tribunal_class_year": [
            {"tribunal": tribunal, "class_code": code, "filing_year": year, "count": count}
            for (tribunal, code, year), count in sorted(cross.items())
        ],
        "monthly_movements": rows(months, "month"),
    }
