'use strict';
// NONPRODUCT controlled scratch journal predicate only; NOT host/provider custody.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {sha}=require('./fixture.cjs');
const {validate,LIMIT}=require('./intent.cjs');
function reserve(root,record){
  const r=validate(record);
  assert.equal(fs.realpathSync(root),root,'caller must bind exact existing isolated root');
  assert.ok(fs.lstatSync(root).isDirectory());
  assert.match(r.receipt.id,/^fixture-[0-9]+$/);
  const data=Buffer.from(record,'utf8');assert.ok(data.length<=LIMIT.intent);
  const file=path.join(root,r.receipt.id+'.intent.json');
  // O_EXCL; existing path, including symlink, is never overwritten.
  const fd=fs.openSync(file,'wx',0o400);
  try{fs.writeFileSync(fd,data);fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
  const dir=fs.openSync(root,'r');try{fs.fsyncSync(dir);}finally{fs.closeSync(dir);}
  const observed=fs.readFileSync(file);assert.deepEqual(observed,data);
  return Object.freeze({id:r.receipt.id,attempt:r.command.attempt,bytes:data.length,sha256:sha(data),file});
}
module.exports={reserve};
