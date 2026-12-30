-- SQL analysis of the 4,905 final decisions (981 questions x 5 versions).
-- Run all: python run_sql.py      Each block starts with "-- name:" and is saved to results/sql/.

-- name: 01_versions
-- How did each version do?
SELECT d.version, COUNT(*) AS questions, SUM(d.released) AS answers_given, SUM(d.wrong) AS wrong,
       ROUND(100.0 * SUM(d.wrong) / COUNT(*), 1) AS wrong_pct_of_questions,
       ROUND(100.0 * SUM(d.wrong) / SUM(d.released), 1) AS wrong_pct_of_answers,
       ROUND(100.0 * SUM(d.released * q.answerable) / SUM(q.answerable), 1) AS coverage_pct,
       ROUND(1000 * AVG(d.usd), 2) AS dollars_per_1000
FROM decisions d JOIN questions q USING (set_name, id)
WHERE d.set_name = 'final'
GROUP BY d.version ORDER BY wrong DESC;

-- name: 02_wrong_by_page_available
-- Are mistakes made when the right page is there, or when it is missing?
SELECT d.version, CASE q.answerable WHEN 1 THEN 'page available' ELSE 'page taken out' END AS page,
       COUNT(*) AS questions, SUM(d.wrong) AS wrong,
       ROUND(100.0 * SUM(d.wrong) / COUNT(*), 1) AS wrong_pct
FROM decisions d JOIN questions q USING (set_name, id)
WHERE d.set_name = 'final' GROUP BY 1, 2 ORDER BY 2, 5 DESC;

-- name: 03_wrong_by_answer_kind
-- Which kinds of answer go wrong?
SELECT q.kind, COUNT(DISTINCT q.id) AS questions,
       SUM(CASE WHEN d.version = 'basic' THEN d.wrong END) AS basic_wrong,
       SUM(CASE WHEN d.version = 'two_way' THEN d.wrong END) AS two_way_wrong,
       SUM(CASE WHEN d.version = 'agent3' THEN d.wrong END) AS agent3_wrong,
       ROUND(100.0 * SUM(CASE WHEN d.version = 'agent3' THEN d.wrong END)
             / SUM(CASE WHEN d.version = 'agent3' THEN d.released END), 1) AS agent3_wrong_pct_of_answers
FROM decisions d JOIN questions q USING (set_name, id)
WHERE d.set_name = 'final' GROUP BY q.kind ORDER BY questions DESC;

-- name: 04_which_page_did_wrong_answers_cite
-- A wrong answer: right page misread, or wrong page used?
SELECT d.version,
       CASE WHEN d.cites_right_page THEN '1 right page, misread'
            WHEN d.first_cited_page IS NULL THEN '5 no page cited'
            WHEN c.company <> a.company THEN '4 another company'
            WHEN c.report_year <> a.report_year THEN '3 same company, another year'
            ELSE '2 same company and year, another page' END AS source_of_the_wrong_answer,
       COUNT(*) AS wrong,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY d.version), 0) AS pct_of_wrong
FROM decisions d JOIN questions q USING (set_name, id)
JOIN pages a ON a.page = q.answer_page
LEFT JOIN pages c ON c.page = d.first_cited_page
WHERE d.set_name = 'final' AND d.wrong = 1 GROUP BY 1, 2 ORDER BY 1, 2;

-- name: 05_same_mistakes
-- What happened to the questions that plain two-way search got wrong?
SELECT t.result AS two_way_result, g.result AS agent3_result, COUNT(*) AS questions
FROM decisions t JOIN decisions g USING (set_name, id)
WHERE t.set_name = 'final' AND t.version = 'two_way' AND g.version = 'agent3'
GROUP BY 1, 2 ORDER BY 1, 3 DESC;

-- name: 06_how_many_versions_are_wrong
-- Are the same questions hard for every version?
WITH per_question AS (
  SELECT id, SUM(wrong) AS versions_wrong, SUM(CASE WHEN version = 'agent3' THEN wrong END) AS agent3
  FROM decisions WHERE set_name = 'final' GROUP BY id)
SELECT versions_wrong, COUNT(*) AS questions, SUM(agent3) AS of_which_agent3_wrong
FROM per_question GROUP BY versions_wrong ORDER BY versions_wrong;

-- name: 07_where_wrong_answers_come_from
-- For each released wrong agent3 answer: was the first draft already wrong, and did any check object?
WITH first_draft AS (
  SELECT id, result FROM agent_steps
  WHERE set_name = 'final' AND version = 'agent3' AND step_no = 1),
objections AS (
  SELECT id, SUM(objection <> '') AS n FROM agent_steps
  WHERE set_name = 'final' AND version = 'agent3' GROUP BY id)
SELECT f.result AS first_draft, CASE WHEN o.n > 0 THEN 'yes' ELSE 'no' END AS any_check_objected,
       COUNT(*) AS released_wrong
FROM decisions d JOIN first_draft f USING (id) JOIN objections o USING (id)
WHERE d.set_name = 'final' AND d.version = 'agent3' AND d.wrong = 1 GROUP BY 1, 2 ORDER BY 3 DESC;

-- name: 08_what_each_check_objected_to
-- For each check: how often it objected, and whether the answer it objected to was in fact wrong.
SELECT CASE step WHEN 'figures' THEN '1 figures (plain code)' WHEN 'evidence' THEN '2 evidence (Luna)'
                 ELSE '3 second check (Sol)' END AS checked_by,
       COUNT(*) AS answers_looked_at, SUM(result IN ('wrong', 'unreadable')) AS were_wrong,
       SUM(objection <> '') AS objections,
       SUM(objection <> '' AND result IN ('wrong', 'unreadable')) AS fair_objections,
       SUM(objection <> '' AND result = 'right') AS objected_to_a_right_answer
FROM agent_steps WHERE set_name = 'final' AND version = 'agent3' AND step <> 'draft'
GROUP BY 1 ORDER BY 1;

-- name: 09_why_questions_go_to_a_person
SELECT CASE WHEN d.handed_over_because LIKE 'not found%' THEN 'answer not found on the pages'
            WHEN d.handed_over_because LIKE 'the formula%' OR d.handed_over_because LIKE 'f_ =%'
              OR d.handed_over_because LIKE 'f_ names%' OR d.handed_over_because = 'no figures given'
              THEN 'figures or sum failed the code check'
            ELSE 'a checker objected' END AS reason,
       COUNT(*) AS questions,
       SUM(q.answerable = 0) AS page_was_taken_out,
       SUM(EXISTS (SELECT 1 FROM agent_steps s WHERE s.set_name = d.set_name AND s.id = d.id
                   AND s.version = d.version AND s.result = 'right')) AS had_a_right_draft
FROM decisions d JOIN questions q USING (set_name, id)
WHERE d.set_name = 'final' AND d.version = 'agent3' AND d.released = 0
GROUP BY 1 ORDER BY 2 DESC;

-- name: 10_concentration
-- Do a few pages hold most of the mistakes? (window functions)
WITH by_page AS (
  SELECT q.answer_page, COUNT(*) AS questions, SUM(d.wrong) AS wrong
  FROM decisions d JOIN questions q USING (set_name, id)
  WHERE d.set_name = 'final' AND d.version = 'agent3' GROUP BY q.answer_page),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (ORDER BY wrong DESC, questions) AS place,
         SUM(wrong) OVER (ORDER BY wrong DESC, questions ROWS UNBOUNDED PRECEDING) AS running,
         SUM(wrong) OVER () AS total, COUNT(*) OVER () AS pages FROM by_page)
SELECT wrong AS wrong_on_page, COUNT(*) AS pages_like_this, SUM(questions) AS questions,
       MAX(running) AS wrong_so_far, ROUND(100.0 * MAX(running) / total, 0) AS pct_of_all_wrong,
       ROUND(100.0 * MAX(place) / pages, 1) AS pct_of_pages
FROM ranked GROUP BY wrong ORDER BY wrong DESC;

-- name: 11_cost_by_step
SELECT step, COUNT(*) AS calls, ROUND(SUM(usd), 2) AS dollars,
       ROUND(100.0 * SUM(usd) / SUM(SUM(usd)) OVER (), 0) AS pct_of_cost
FROM agent_steps WHERE set_name = 'final' AND version = 'agent3'
GROUP BY step ORDER BY dollars DESC;

-- name: 12_searches_and_mistakes
SELECT searches, COUNT(*) AS questions, SUM(released) AS answers_given, SUM(wrong) AS wrong,
       ROUND(100.0 * SUM(wrong) / SUM(released), 1) AS wrong_pct_of_answers,
       ROUND(AVG(seconds), 1) AS average_seconds
FROM decisions WHERE set_name = 'final' AND version = 'agent3' GROUP BY searches;
