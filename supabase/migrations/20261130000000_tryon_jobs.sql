-- Private durable state; reservations consume quota even when inference is uncertain.
-- IDs are durable audit values, not cascading references to user-deletable content.
create table public.tryon_jobs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  outfit_id uuid not null,
  garment_item_id uuid not null,
  fingerprint text not null check (fingerprint ~ '^[0-9a-f]{64}$'),
  status text not null default 'pending' check (status in ('pending','running','succeeded','failed')),
  result_path text,
  error_code text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, fingerprint)
);
alter table public.tryon_jobs enable row level security;
revoke all on public.tryon_jobs from anon, authenticated;
grant select on public.tryon_jobs to authenticated;
create policy tryon_jobs_owner_read on public.tryon_jobs for select to authenticated
  using (user_id = (select auth.uid()));
grant all on public.tryon_jobs to service_role;
create index tryon_jobs_created on public.tryon_jobs(created_at);

create function public.reserve_tryon_job(p_user_id uuid, p_outfit_id uuid, p_garment_item_id uuid,
  p_fingerprint text, p_user_limit integer, p_global_limit integer)
returns jsonb language plpgsql security definer set search_path = public, pg_temp as $$
declare j public.tryon_jobs; month_start timestamptz := date_trunc('month', now() at time zone 'UTC') at time zone 'UTC';
begin
  if p_user_limit is null or p_global_limit is null or p_user_limit < 1 or p_global_limit < 1
      or p_user_limit > 1000 or p_global_limit > 10000 then
    raise exception 'TRYON_DISABLED';
  end if;
  -- All reservations share the global quota lock; an expired edge worker must never rerun a charged job.
  perform pg_advisory_xact_lock(611300000);
  if not exists (select 1 from public.outfits o join public.outfit_items oi on oi.outfit_id=o.id
      join public.wardrobe_items w on w.id=oi.wardrobe_item_id
      where o.id=p_outfit_id and o.user_id=p_user_id and w.id=p_garment_item_id and w.user_id=p_user_id) then
    raise exception 'TRYON_NOT_FOUND';
  end if;
  select * into j from public.tryon_jobs where user_id=p_user_id and fingerprint=p_fingerprint;
  if found then return jsonb_build_object('created',false,'job',to_jsonb(j)); end if;
  if (select count(*) from public.tryon_jobs where created_at >= month_start) >= p_global_limit
    or (select count(*) from public.tryon_jobs where user_id=p_user_id and created_at >= month_start) >= p_user_limit then
    raise exception 'TRYON_QUOTA_EXCEEDED';
  end if;
  insert into public.tryon_jobs(user_id,outfit_id,garment_item_id,fingerprint)
    values(p_user_id,p_outfit_id,p_garment_item_id,p_fingerprint) returning * into j;
  return jsonb_build_object('created',true,'job',to_jsonb(j));
end;
$$;
revoke all on function public.reserve_tryon_job(uuid,uuid,uuid,text,integer,integer) from public,anon,authenticated;
grant execute on function public.reserve_tryon_job(uuid,uuid,uuid,text,integer,integer) to service_role;
