-- One row per source record. Missing IDs are not treated as duplicates.
WITH ranked AS (
    SELECT e.*, COUNT(*) OVER (PARTITION BY encounter_id) AS copies
    FROM encounters e
)
SELECT r.row_id, r.encounter_id,
       r.encounter_id IS NULL AS DQ01,
       r.encounter_id IS NOT NULL AND copies > 1 AS DQ02,
       r.patient_id IS NULL AS DQ03,
       r.patient_id IS NOT NULL AND p.patient_id IS NULL AS DQ04,
       valid_date(admitted) = 0 AS DQ05,
       discharged IS NOT NULL AND valid_date(discharged) = 0 AS DQ06,
       valid_date(admitted) AND valid_date(discharged)
           AND discharged < admitted AS DQ07,
       status IS 'closed' AND discharged IS NULL AS DQ08,
       status IS NULL OR status NOT IN ('open','closed') AS DQ09,
       status IS 'open' AND discharged IS NOT NULL AS DQ10
FROM ranked r LEFT JOIN patients p ON p.patient_id = r.patient_id
ORDER BY r.row_id;
