-- Walls -> sections -> subsections, mirroring Wall, Section and Subsection in
-- src/core/models.py. A climb no longer belongs to one section: climb_subsections lists the
-- subsections it touches from start to finish, so it can cross subsections and sections.
--
-- This replaces the old placeholder sections. Deleting them also deletes their climbs and
-- every ascent and comment on those climbs. Afterwards run supabase/seed.sql again: it skips
-- rows that already exist and adds the new layout and placeholder climbs.

delete from sections;  -- cascades to climbs, ascents and comments

create table walls (
    id         text primary key,
    gym_id     text not null references gyms (id) on delete cascade,
    name       text not null,  -- "Back Wall"
    short_name text not null,  -- "Back", as in "Back 1"
    position   int  not null,
    unique (gym_id, position)
);

-- Sections are numbered per wall now, and named after their subsections.
alter table sections drop column gym_id;  -- also drops unique (gym_id, number)
alter table sections drop column name;
alter table sections add column wall_id text not null references walls (id) on delete cascade;
-- Set only for a section that wraps around onto a second wall; it is listed on both.
alter table sections add column also_on_wall_id text references walls (id) on delete set null;
alter table sections add unique (wall_id, number);
alter table sections add check (also_on_wall_id <> wall_id);

create table subsections (
    id         text primary key,
    section_id text not null references sections (id) on delete cascade,
    name       text not null,
    position   int  not null,
    image      text,
    unique (section_id, position)
);

alter table climbs drop column section_id;  -- also drops climbs_section_id_idx

create table climb_subsections (
    climb_id      text not null references climbs (id) on delete cascade,
    subsection_id text not null references subsections (id) on delete cascade,
    position      int  not null,  -- 1 where the climb starts
    primary key (climb_id, subsection_id),
    unique (climb_id, position)
);
create index climb_subsections_subsection_id_idx on climb_subsections (subsection_id);

-- Everyone can read the layout; only the dashboard (service role) changes it.
alter table walls             enable row level security;
alter table subsections       enable row level security;
alter table climb_subsections enable row level security;

create policy "public read" on walls             for select using (true);
create policy "public read" on subsections       for select using (true);
create policy "public read" on climb_subsections for select using (true);

grant select on walls, subsections, climb_subsections to anon, authenticated;
