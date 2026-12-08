-- Friends: each climber's list of other climbers they follow (FriendRepository in
-- src/core/repositories.py). One-way, so adding someone needs no answer from them.
-- A climber can only see, add and remove their own friends; guests have none.

create table friendships (
    user_id    text not null references app_users (id) on delete cascade,
    friend_id  text not null references app_users (id) on delete cascade,
    created_at timestamptz not null default now(),
    primary key (user_id, friend_id),
    check (user_id <> friend_id)
);

alter table friendships enable row level security;

create policy "see your own friends" on friendships for select to authenticated
    using (user_id = (select auth.uid())::text);
create policy "add your own friends" on friendships for insert to authenticated
    with check (user_id = (select auth.uid())::text);
create policy "remove your own friends" on friendships for delete to authenticated
    using (user_id = (select auth.uid())::text);

grant select, insert, delete on friendships to authenticated;
