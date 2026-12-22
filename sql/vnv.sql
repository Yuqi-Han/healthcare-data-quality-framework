-- Compare all synthetic source/target pairs within an asset, even after row swaps.
-- One best candidate per output row. Each indicator is independently normalized.
WITH pairs AS (
  SELECT t.record_id AS target_id, s.record_id AS source_id,
         upper(trim(t.member_id)) = upper(trim(s.member_id)) AS id_hit,
         lower(trim(t.email)) = lower(trim(s.email)) AS email_hit,
         lower(trim(t.surname)) = lower(trim(s.surname)) AS name_hit,
         t.birth_date = s.birth_date AS dob_hit
  FROM target t CROSS JOIN reference s
), scores AS (
  SELECT *, id_hit*:member_id + email_hit*:email +
            name_hit*:surname + dob_hit*:birth_date AS score
  FROM pairs
), ranked AS (
  SELECT *, ROW_NUMBER() OVER
    (PARTITION BY target_id ORDER BY score DESC, source_id) AS rn
  FROM scores
)
SELECT target_id, score, id_hit, email_hit, name_hit, dob_hit
FROM ranked WHERE rn=1 AND score>0 ORDER BY target_id;
