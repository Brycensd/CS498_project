-- Initial schema. Tables mirror the dataclasses in src/core/models.py one-to-one;
-- ids are text so the seeded ids ("s1c1") and new_id() hex UUIDs both fit.

create table gyms (
    id   text primary key,
    name text not null
);

create table sections (
    id         text primary key,
    gym_id     text not null references gyms (id) on delete cascade,
    number     int  not null,
    name       text not null,
    wall_image text,
    unique (gym_id, number)
);

create table climbs (
    id         text primary key,
    section_id text not null references sections (id) on delete cascade,
    grade      int  not null check (grade >= 0),
    tag        text not null check (
        tag in ('Red', 'Yellow', 'Green', 'White', 'Blue', 'Black', 'Purple', 'Orange', 'Pink')
    ),
    hold_color text not null,
    image      text
);
create index climbs_section_id_idx on climbs (section_id);

-- App users (profiles). Named app_users so it never collides with Supabase's auth.users.
create table app_users (
    id           text primary key,
    display_name text not null,
    avatar       text,
    bio          text not null default ''
);

create table ascents (
    id         text primary key,
    user_id    text not null references app_users (id) on delete cascade,
    climb_id   text not null references climbs (id) on delete cascade,
    style      text not null check (style in ('flash', 'send', 'repeat')),
    climbed_at timestamptz not null
);
create index ascents_user_id_idx on ascents (user_id);
create index ascents_climb_id_idx on ascents (climb_id);

create table comments (
    id         text primary key,
    climb_id   text not null references climbs (id) on delete cascade,
    user_id    text not null references app_users (id) on delete cascade,
    text       text not null,
    created_at timestamptz not null
);
create index comments_climb_id_idx on comments (climb_id);

create table news_posts (
    id        text primary key,
    title     text not null,
    body      text not null,
    posted_at timestamptz not null,
    event_on  date
);

-- Row level security. The app has no sign-in yet, so it talks to the database with the
-- public anon key: anyone can read everything and can log ascents, post comments and edit
-- profiles. Tighten these to auth.uid() checks once Supabase Auth is wired in.
alter table gyms       enable row level security;
alter table sections   enable row level security;
alter table climbs     enable row level security;
alter table app_users  enable row level security;
alter table ascents    enable row level security;
alter table comments   enable row level security;
alter table news_posts enable row level security;

create policy "public read" on gyms       for select using (true);
create policy "public read" on sections   for select using (true);
create policy "public read" on climbs     for select using (true);
create policy "public read" on app_users  for select using (true);
create policy "public read" on ascents    for select using (true);
create policy "public read" on comments   for select using (true);
create policy "public read" on news_posts for select using (true);

create policy "anyone can log ascents"    on ascents   for insert with check (true);
create policy "anyone can comment"        on comments  for insert with check (true);
create policy "anyone can edit profiles"  on app_users for update using (true) with check (true);

-- Table privileges. New Supabase projects don't grant the API roles access to tables made
-- in SQL, so grant exactly what the policies above allow. RLS still filters every row.
grant select on gyms, sections, climbs, app_users, ascents, comments, news_posts
    to anon, authenticated;
grant insert on ascents, comments to anon, authenticated;
grant update on app_users to anon, authenticated;
