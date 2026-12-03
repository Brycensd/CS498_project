-- Demo data, generated from core.memory_repo.seed_repositories() so a fresh database
-- matches the in-memory app. Applied by `supabase db reset` or pasted into the SQL editor.

insert into gyms (id, name) values
    ('g1', 'Demo Gym');

insert into sections (id, gym_id, number, name, wall_image) values
    ('s1', 'g1', 1, 'Section 1', 'walls/section_1.jpg'),
    ('s2', 'g1', 2, 'Section 2', 'walls/section_2.jpg'),
    ('s3', 'g1', 3, 'Section 3', 'walls/section_3.jpg'),
    ('s4', 'g1', 4, 'Section 4', 'walls/section_4.jpg');

insert into climbs (id, section_id, grade, tag, hold_color, image) values
    ('s1c1', 's1', 0, 'Red', 'Red', null),
    ('s1c2', 's1', 3, 'White', 'White', null),
    ('s1c3', 's1', 1, 'Yellow', 'Blue', null),
    ('s1c4', 's1', 1, 'Yellow', 'Red', null),
    ('s1c5', 's1', 8, 'Pink', 'Yellow', null),
    ('s2c1', 's2', 4, 'Blue', 'Pink', null),
    ('s2c2', 's2', 5, 'Black', 'Green', null),
    ('s2c3', 's2', 6, 'Purple', 'Yellow', null),
    ('s2c4', 's2', 3, 'White', 'Green', null),
    ('s2c5', 's2', 0, 'Red', 'Blue', null),
    ('s3c1', 's3', 7, 'Orange', 'Blue', null),
    ('s3c2', 's3', 4, 'Blue', 'Green', null),
    ('s3c3', 's3', 3, 'White', 'Red', null),
    ('s3c4', 's3', 6, 'Purple', 'White', null),
    ('s3c5', 's3', 2, 'Green', 'Red', null),
    ('s4c1', 's4', 5, 'Black', 'Purple', null),
    ('s4c2', 's4', 8, 'Pink', 'Green', null),
    ('s4c3', 's4', 7, 'Orange', 'Purple', null),
    ('s4c4', 's4', 1, 'Yellow', 'Yellow', null);

insert into app_users (id, display_name, avatar, bio) values
    ('u1', 'Daniel Woods', 'avatars/daniel_woods.png', 'Boulderer. Usually on the Section 4 overhang after work.'),
    ('maya', 'Maya Chen', null, ''),
    ('leo', 'Leo Park', null, ''),
    ('ana', 'Ana Ruiz', null, ''),
    ('ben', 'Ben Okafor', null, ''),
    ('chris', 'Chris Dunn', null, ''),
    ('dana', 'Dana Fox', null, ''),
    ('fay', 'Fay Lin', null, ''),
    ('eli', 'Eli Grant', null, ''),
    ('gus', 'Gus Moreno', null, '');

insert into ascents (id, user_id, climb_id, style, climbed_at) values
    ('a1', 'u1', 's2c3', 'flash', '2026-10-03T18:00:00+00:00'),
    ('a2', 'u1', 's3c1', 'send', '2026-10-10T18:00:00+00:00'),
    ('a3', 'u1', 's1c5', 'send', '2026-10-17T18:00:00+00:00'),
    ('a4', 'u1', 's4c2', 'flash', '2026-10-24T18:00:00+00:00'),
    ('mayaa1', 'maya', 's3c1', 'send', '2026-10-01T18:00:00+00:00'),
    ('mayaa2', 'maya', 's1c5', 'send', '2026-10-02T18:00:00+00:00'),
    ('leoa1', 'leo', 's4c2', 'send', '2026-10-01T18:00:00+00:00'),
    ('leoa2', 'leo', 's4c2', 'repeat', '2026-10-02T18:00:00+00:00'),
    ('anaa1', 'ana', 's2c3', 'send', '2026-10-01T18:00:00+00:00'),
    ('anaa2', 'ana', 's3c1', 'send', '2026-10-02T18:00:00+00:00'),
    ('anaa3', 'ana', 's4c3', 'send', '2026-10-03T18:00:00+00:00'),
    ('bena1', 'ben', 's4c3', 'send', '2026-10-01T18:00:00+00:00'),
    ('chrisa1', 'chris', 's2c2', 'send', '2026-10-01T18:00:00+00:00'),
    ('chrisa2', 'chris', 's3c4', 'send', '2026-10-02T18:00:00+00:00'),
    ('danaa1', 'dana', 's2c2', 'send', '2026-10-01T18:00:00+00:00'),
    ('danaa2', 'dana', 's4c1', 'send', '2026-10-02T18:00:00+00:00'),
    ('faya1', 'fay', 's2c1', 'send', '2026-10-01T18:00:00+00:00'),
    ('faya2', 'fay', 's4c1', 'send', '2026-10-02T18:00:00+00:00'),
    ('elia1', 'eli', 's1c2', 'send', '2026-10-01T18:00:00+00:00'),
    ('elia2', 'eli', 's2c4', 'send', '2026-10-02T18:00:00+00:00'),
    ('elia3', 'eli', 's3c3', 'send', '2026-10-03T18:00:00+00:00'),
    ('gusa1', 'gus', 's1c1', 'send', '2026-10-01T18:00:00+00:00');

insert into news_posts (id, title, body, posted_at, event_on) values
    ('n1', 'Anniversary Party', 'Celebrate the gym''s anniversary with us: a community comp, fresh sets on every wall, food and prizes. All levels welcome.', '2026-11-01T09:00:00+00:00', '2026-11-07');
