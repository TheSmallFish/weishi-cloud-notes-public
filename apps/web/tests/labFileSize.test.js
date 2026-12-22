import test from 'node:test'
import assert from 'node:assert/strict'
import { fileSize } from '../src/labs/labApi.js'

test('file limits stay exact below one MB and at unit boundaries', () => {
  assert.equal(fileSize(0), '0 B')
  assert.equal(fileSize(1), '1 B')
  assert.equal(fileSize(1024), '1 KB')
  assert.equal(fileSize(1025), '1,025 B')
  assert.equal(fileSize(2048), '2 KB')
  assert.equal(fileSize(1024 * 1024), '1 MB')
  assert.equal(fileSize(20 * 1024 * 1024), '20 MB')
})
