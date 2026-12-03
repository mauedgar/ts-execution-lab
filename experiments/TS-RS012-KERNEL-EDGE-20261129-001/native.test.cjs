'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {nativeDispatch}=require('./edge.cjs');
test('native dispatch remains structurally unavailable',()=>assert.throws(()=>nativeDispatch(),/UNBOUND_NO_DISPATCH/));
// This is a source guard test, NOT PostgreSQL validation.
