import csv
import io
import json
import sqlite3
import xml.etree.ElementTree as ET

FIELDS = ("record_id", "member_id", "surname", "email", "birth_date", "plan")
WIDTHS = (6, 8, 14, 32, 10, 6)
FORMATS = ("SQLite", "CSV", "JSON", "XML", "Fixed", "EDI-like")


def roundtrip(fmt, rows):
    """Serialize and read a batch. Reject unclassified or truncated fields."""
    if not rows or any(set(r) != set(FIELDS) for r in rows):
        raise ValueError("Unexpected schema or empty batch")
    if fmt == "SQLite":
        db = sqlite3.connect(":memory:")
        try:
            db.row_factory = sqlite3.Row
            db.execute("CREATE TABLE batch (" + ",".join(FIELDS) + ")")
            db.executemany(
                "INSERT INTO batch VALUES (?,?,?,?,?,?)",
                [tuple(r[k] for k in FIELDS) for r in rows],
            )
            return [dict(r) for r in db.execute("SELECT * FROM batch")]
        finally:
            db.close()
    if fmt == "JSON":
        payload = [
            {
                "record_id": r["record_id"],
                "plan": r["plan"],
                "member": {k: r[k] for k in FIELDS[1:-1]},
            }
            for r in rows
        ]
        return [
            dict(r["member"], record_id=r["record_id"], plan=r["plan"])
            for r in json.loads(json.dumps(payload))
        ]
    if fmt == "XML":
        root = ET.Element("batch")
        for row in rows:
            item = ET.SubElement(root, "record")
            for key in FIELDS:
                ET.SubElement(item, key).text = row[key]
        return [
            {e.tag: e.text or "" for e in r} for r in ET.fromstring(ET.tostring(root))
        ]
    if fmt == "CSV":
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
        return list(csv.DictReader(io.StringIO(stream.getvalue())))
    if fmt == "Fixed":
        decoded = []
        for row in rows:
            if any(len(row[k]) > w for k, w in zip(FIELDS, WIDTHS)):
                raise ValueError("Fixed-width overflow")
            line = "".join(row[k].ljust(w) for k, w in zip(FIELDS, WIDTHS))
            pos, record = 0, {}
            for k, w in zip(FIELDS, WIDTHS):
                record[k] = line[pos : pos + w].rstrip()
                pos += w
            decoded.append(record)
        return decoded
    if fmt == "EDI-like":
        if any(set(v) & set("*~") for row in rows for v in row.values()):
            raise ValueError("Reserved delimiter")
        text = "".join("MBR*" + "*".join(row[k] for k in FIELDS) + "~" for row in rows)
        return [
            dict(zip(FIELDS, seg.split("*")[1:], strict=True))
            for seg in text[:-1].split("~")
        ]
    raise ValueError("Unsupported fixture format")
