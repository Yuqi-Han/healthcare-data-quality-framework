-- Match each protected field independently. Keep scores local to a single source.
WITH hits AS (
  SELECT t.record_id AS target_id, s.record_id AS source_id, 'member_id' AS field
  FROM target t JOIN reference s ON upper(trim(t.member_id)) = upper(trim(s.member_id))
  UNION ALL
  SELECT t.record_id, s.record_id, 'email'
  FROM target t JOIN reference s ON lower(trim(t.email)) = lower(trim(s.email))
  UNION ALL
  SELECT t.record_id, s.record_id, 'surname'
  FROM target t JOIN reference s ON lower(trim(t.surname)) = lower(trim(s.surname))
  UNION ALL
  SELECT t.record_id, s.record_id, 'birth_date'
  FROM target t JOIN reference s ON t.birth_date = s.birth_date
), candidates AS (
  SELECT target_id, source_id,
         max(field = 'member_id') AS id_hit,
         max(field = 'email') AS email_hit,
         max(field = 'surname') AS name_hit,
         max(field = 'birth_date') AS dob_hit
  FROM hits GROUP BY target_id, source_id
)
SELECT target_id,
       max(id_hit * :member_id + email_hit * :email +
           name_hit * :surname + dob_hit * :birth_date) AS best_score,
       max(id_hit), max(email_hit), max(name_hit), max(dob_hit)
FROM candidates GROUP BY target_id ORDER BY target_id;
