// Test tooling only: npm install --prefix <tool-dir> @electric-sql/pglite; PGLITE_MODULE=<tool-dir>/node_modules/@electric-sql/pglite/dist/index.js node scripts/test_tryon_sql.mjs
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
const modulePath = process.env.PGLITE_MODULE;
if (!modulePath) throw new Error('Set PGLITE_MODULE to the external test-tool module; no production dependency is required');
const { PGlite } = await import(pathToFileURL(modulePath));
const db = new PGlite();
try {
  await db.exec(`
    create role anon;
    create role authenticated;
    create role service_role bypassrls;
    create schema auth;
    create function auth.uid() returns uuid language sql stable as
      $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
    grant usage on schema auth to authenticated;
    create table public.profiles(id uuid primary key);
    create table public.outfits(id uuid primary key, user_id uuid references public.profiles(id) on delete cascade);
    create table public.wardrobe_items(id uuid primary key, user_id uuid references public.profiles(id) on delete cascade);
    create table public.outfit_items(outfit_id uuid references public.outfits(id) on delete cascade, wardrobe_item_id uuid references public.wardrobe_items(id) on delete cascade);
  `);
  await db.exec(await readFile(new URL('../supabase/migrations/20261130000000_tryon_jobs.sql', import.meta.url), 'utf8'));
  const u1='00000000-0000-4000-8000-000000000001',u2='00000000-0000-4000-8000-000000000002';
  const o1='00000000-0000-4000-8000-000000000011',o2='00000000-0000-4000-8000-000000000012';
  const w1='00000000-0000-4000-8000-000000000021',w2='00000000-0000-4000-8000-000000000022';
  for (const u of [u1,u2]) await db.query('insert into profiles values ($1)',[u]);
  for (const [o,w,u] of [[o1,w1,u1],[o2,w2,u2]]) {
    await db.query('insert into outfits values ($1,$2)',[o,u]);
    await db.query('insert into wardrobe_items values ($1,$2)',[w,u]);
    await db.query('insert into outfit_items values ($1,$2)',[o,w]);
  }
  const reserve=async(u,o,w,fp,ul=2,gl=3)=> (await db.query('select reserve_tryon_job($1,$2,$3,$4,$5,$6) as r',[u,o,w,fp.repeat(64),ul,gl])).rows[0].r;
  const first=await reserve(u1,o1,w1,'a');assert.equal(first.created,true);
  const repeats=await Promise.all(Array.from({length:8},()=>reserve(u1,o1,w1,'a')));
  assert.ok(repeats.every(r=>!r.created&&r.job.id===first.job.id));
  await assert.rejects(()=>reserve(u1,o2,w2,'a'),/TRYON_NOT_FOUND/);
  await assert.rejects(()=>reserve(u1,o1,w1,'b',0,3),/TRYON_DISABLED/);
  assert.equal((await reserve(u1,o1,w1,'b')).created,true);
  await assert.rejects(()=>reserve(u1,o1,w1,'c'),/TRYON_QUOTA_EXCEEDED/);
  assert.equal((await reserve(u1,o1,w1,'a')).created,false);
  assert.equal((await reserve(u2,o2,w2,'d')).created,true);
  await assert.rejects(()=>reserve(u2,o2,w2,'e'),/TRYON_QUOTA_EXCEEDED/);
  await db.query("select set_config('request.jwt.claim.sub',$1,false)",[u1]);
  await db.exec('set role authenticated');
  assert.equal((await db.query('select * from tryon_jobs')).rows.length,2);
  await assert.rejects(()=>db.query('delete from tryon_jobs'),/permission denied/);
  await assert.rejects(()=>reserve(u1,o1,w1,'f'),/permission denied/);
  await db.exec('reset role');
  await db.query('delete from outfits where id=$1',[o1]);
  await db.query('delete from wardrobe_items where id=$1',[w1]);
  await db.query('delete from profiles where id=$1',[u1]);
  assert.equal((await db.query('select count(*)::int as n from tryon_jobs')).rows[0].n,3,'user deletions must not reset global quota');
  await assert.rejects(()=>reserve(u2,o2,w2,'e'),/TRYON_QUOTA_EXCEEDED/);
  console.log('SQL VERIFIED: reservation, repeated requests, ownership, quota, RLS, RPC permissions, deletion-resistant quota');
  console.log('Limit: PGlite has one connection; this verifies PostgreSQL execution but not multi-connection advisory-lock contention.');
} finally { await db.close(); }
