from collections import Counter

from app.application.ports import ApolloFileReader, ImportRepo, ProspectRepo
from app.domain.prospect import ImportFile, ProspectStatus


def import_apollo_file(filename: str, data: bytes, reader: ApolloFileReader, prospects: ProspectRepo, imports: ImportRepo) -> ImportFile:
    """leer -> perfilar (reader) -> dedupe -> guardar. Los descartados se guardan con su motivo; los duplicados del archivo se omiten."""
    rows = reader.read(filename, data)
    unicos, vistos, reasons = [], set(), Counter()
    for p in rows:
        claves = {k for k in (p.apollo_contact_id, p.email) if k}
        if claves & vistos:
            reasons['duplicado_en_archivo'] += 1
            continue
        vistos |= claves
        unicos.append(p)
        if p.status == ProspectStatus.DESCARTADO:
            reasons[p.discard_reason] += 1
    prospects.upsert_many(unicos)
    skipped = sum(reasons.values())
    return imports.add(ImportFile(filename, len(data), len(rows), len(rows) - skipped, skipped, dict(reasons)))
