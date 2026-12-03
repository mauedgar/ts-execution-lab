'use strict';
// Static regression check for exact DDL construction; no SQL parser or database.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {test}=require('node:test');
test('DDL has exactly the three intended tables and complete receipt constraints',()=>{
  const raw=fs.readFileSync(path.join(__dirname,'schema.sql'),'utf8');
  // Fixture DDL uses full-line comments only. Ignore those, not executable lines.
  const s=raw.split('\n').filter(line=>!line.trimStart().startsWith('--')).join('\n');
  const ns='ts_rs012_edge_20261202_001';
  assert.deepEqual([...s.matchAll(/^CREATE TABLE ([^ ]+) \($/gm)].map(x=>x[1]),['head','events','receipts'].map(n=>ns+'.'+n));
  assert.equal((s.match(/^CREATE SCHEMA /gm)||[]).length,1);
  assert.equal((s.match(/^\);$/gm)||[]).length,3);
  assert.equal((s.match(/;/g)||[]).length,4);
  assert.ok(s.includes("previous_event_hash text CHECK (previous_event_hash IS NULL OR previous_event_hash ~ '^[0-9a-f]{64}$'),"));
  assert.ok(s.includes('CHECK ((revision = 1) = (previous_event_hash IS NULL)),'));
  assert.ok(s.includes('UNIQUE(scope,revision,event_hash)'));
  assert.ok(s.includes('CHECK (result_revision = expected_revision + 1),'));
  assert.ok(s.includes('FOREIGN KEY(scope,result_revision,event_hash) REFERENCES '+ns+'.events(scope,revision,event_hash)'));
  assert.equal(s.trimEnd().split('\n').at(-1),');');
});
