const assert = require('node:assert/strict');
const {documentNumber,phone} = require('../static/validation.js');
for (const [kind,raw,expected] of [
  ['UY_CI','12345672','1.234.567-2'],['UY_CI','11111111','1.111.111-1'],
  ['BR_CPF','52998224725','529.982.247-25'],['BR_CPF','10000098744','100.000.987-44'],
  ['BR_RG','12.345.678-X','12345678X'],['PASSPORT','ab123456','AB123456']]) {
  assert.deepEqual(documentNumber(kind,raw),{value:expected,error:''});
}
for (const [kind,raw] of [['UY_CI','12345673'],['UY_CI','ABC12345672'],['UY_CI','00000000'],['BR_CPF','11111111111'],['BR_CPF','52998224726'],['PASSPORT','abcd']]) assert.ok(documentNumber(kind,raw).error);
for (const [country,raw,expected] of [
  ['UY','099123456','+598 99 123 456'],['UY','+59899123456','+598 99 123 456'],['UY','46221234','+598 4622 1234'],
  ['BR','55999991234','+55 (55) 99999-1234'],['BR','5541234567','+55 (55) 4123-4567'],['OTHER','+54 911 1234 5678','+5491112345678']]) assert.deepEqual(phone(country,raw),{value:expected,error:''});
for (const [country,raw] of [['UY','hola099123456'],['UY','1234'],['BR','(00)999991234'],['BR','+59899123456'],['OTHER','5491112345678']]) assert.ok(phone(country,raw).error);
console.log('Validadores del navegador: 23 casos correctos.');
