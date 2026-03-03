-- ============================================================
-- Stock Scout Cloud — Supabase Schema
-- Run this entire file in Supabase → SQL Editor
-- ============================================================

-- 1. Profiles
create table if not exists profiles (
  id           uuid primary key references auth.users(id) on delete cascade,
  created_at   timestamptz default now(),
  display_name text
);

-- 2. Trades
create table if not exists trades (
  id                   bigserial primary key,
  user_id              uuid not null references auth.users(id) on delete cascade,
  created_at           timestamptz default now(),
  symbol               text not null,
  yahoo_symbol         text not null,
  buy_date             date not null,
  buy_price            numeric(12,4) not null,
  qty                  numeric(12,4) not null,
  horizon_days         int not null default 30,
  expected_return_pct  numeric(8,4),
  expected_exit_price  numeric(12,4),
  thesis               text,
  invalidation_rules   text,
  status               text default 'OPEN' check (status in ('OPEN','CLOSED','CANCELLED'))
);

-- 3. Trade Snapshots
create table if not exists trade_snapshots (
  id                   bigserial primary key,
  trade_id             bigint not null references trades(id) on delete cascade,
  snap_time            timestamptz default now(),
  last_close           numeric(12,4),
  pnl_pct              numeric(10,4),
  pnl_value            numeric(14,4),
  expected_pnl_pct     numeric(10,4),
  expected_pnl_value   numeric(14,4)
);

-- 4. Watchlist
create table if not exists watchlist (
  id           bigserial primary key,
  user_id      uuid not null references auth.users(id) on delete cascade,
  symbol       text not null,
  yahoo_symbol text not null,
  created_at   timestamptz default now(),
  unique (user_id, symbol)  -- prevent duplicates
);

-- Indexes
create index if not exists idx_trades_user      on trades(user_id);
create index if not exists idx_trades_status    on trades(status);
create index if not exists idx_snapshots_trade  on trade_snapshots(trade_id);
create index if not exists idx_watchlist_user   on watchlist(user_id);

-- ============================================================
-- Row Level Security (RLS) — users can only see their own data
-- ============================================================

alter table profiles       enable row level security;
alter table trades         enable row level security;
alter table trade_snapshots enable row level security;
alter table watchlist      enable row level security;

-- Profiles
create policy "Users can view own profile"
  on profiles for select using (auth.uid() = id);
create policy "Users can insert own profile"
  on profiles for insert with check (auth.uid() = id);
create policy "Users can update own profile"
  on profiles for update using (auth.uid() = id);

-- Trades
create policy "Users can view own trades"
  on trades for select using (auth.uid() = user_id);
create policy "Users can insert own trades"
  on trades for insert with check (auth.uid() = user_id);
create policy "Users can update own trades"
  on trades for update using (auth.uid() = user_id);
create policy "Users can delete own trades"
  on trades for delete using (auth.uid() = user_id);

-- Snapshots (access via trade ownership)
create policy "Users can view snapshots of own trades"
  on trade_snapshots for select
  using (trade_id in (select id from trades where user_id = auth.uid()));
create policy "Users can insert snapshots for own trades"
  on trade_snapshots for insert
  with check (trade_id in (select id from trades where user_id = auth.uid()));

-- Watchlist
create policy "Users can view own watchlist"
  on watchlist for select using (auth.uid() = user_id);
create policy "Users can insert to own watchlist"
  on watchlist for insert with check (auth.uid() = user_id);
create policy "Users can delete from own watchlist"
  on watchlist for delete using (auth.uid() = user_id);
