-- The climber's own V-grade for a climb, given when they log it (Ascent.user_grade in
-- src/core/models.py). Optional: null when they didn't pick one. The climb screen shows the
-- average, counting each climber's most recent graded log once.
--
-- No policy changes: "log your own ascents" already lets the signed-in user insert their own
-- rows with any columns, and guests still can't insert.

alter table ascents
    add column user_grade int check (user_grade between 0 and 17);
