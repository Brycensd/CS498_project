-- Star ratings with one decimal place (4.5 stars), not whole stars only. Ascent.stars in
-- src/core/models.py is now a float. The check from the moderation_and_ratings migration
-- (stars between 1 and 5) still applies; numeric(2,1) keeps one decimal and rejects more.

alter table ascents
    alter column stars type numeric(2, 1);
