'use strict';
var BerruttiValidation = (() => {
  const ddd = new Set([11,12,13,14,15,16,17,18,19,21,22,24,27,28,31,32,33,34,35,37,38,41,42,43,44,45,46,47,48,49,51,53,54,55,61,62,63,64,65,66,67,68,69,71,73,74,75,77,79,81,82,83,84,85,86,87,88,89,91,92,93,94,95,96,97,98,99]);
  const result = (value, error = '') => ({value, error});
  const digits = value => value.replace(/[^0-9]/g, '');
  function documentNumber(kind, raw) {
    const value = raw.trim().toUpperCase();
    let d = digits(value);
    if (kind === 'UY_CI') {
      if (!/^[0-9.\-\s]+$/.test(value) || ![7,8].includes(d.length)) return result(value, 'Revisá la cédula. Ejemplo: 1.234.567-2.');
      d = d.padStart(8, '0');
      const weights = [2,9,8,7,6,3,4];
      const check = (10 - weights.reduce((sum,w,i) => sum + Number(d[i]) * w, 0) % 10) % 10;
      if (Number(d) === 0 || Number(d[7]) !== check) return result(value, 'La cédula no coincide con su dígito final.');
      return result(`${d[0]}.${d.slice(1,4)}.${d.slice(4,7)}-${d[7]}`);
    }
    if (kind === 'BR_CPF') {
      if (!/^[0-9.\-\s]+$/.test(value) || d.length !== 11 || new Set(d).size === 1) return result(value, 'El CPF debe tener 11 números válidos.');
      for (const end of [9,10]) {
        let sum = 0;
        for (let i = 0; i < end; i++) sum += Number(d[i]) * (end + 1 - i);
        const remainder = sum % 11;
        if (Number(d[end]) !== (remainder < 2 ? 0 : 11 - remainder)) return result(value, 'Revisá los dígitos finales del CPF.');
      }
      return result(`${d.slice(0,3)}.${d.slice(3,6)}.${d.slice(6,9)}-${d.slice(9)}`);
    }
    if (kind === 'BR_RG') {
      const clean = value.replace(/[.\-\s]/g,'');
      return /^[0-9]{5,13}[0-9X]?$/.test(clean) ? result(clean) : result(value,'Revisá los números del RG y la X, si corresponde.');
    }
    if (kind === 'PASSPORT') {
      const clean = value.replace(/[\s-]/g,'');
      return /^[A-Z0-9]{5,20}$/.test(clean) && /[0-9]/.test(clean) ? result(clean) : result(value,'Usá de 5 a 20 letras o números, con al menos un número.');
    }
    if (kind === 'OTHER') return /^[A-Z0-9][A-Z0-9 ./\-]{1,29}$/.test(value) && /[0-9]/.test(value) ? result(value) : result(value,'Revisá el documento: debe incluir algún número.');
    return result(value,'Elegí el tipo de documento.');
  }
  function phone(country, raw) {
    const value = raw.trim();
    if (!/^\+?[0-9() .-]+$/.test(value)) return result(value,'El teléfono lleva solo números.');
    let d = digits(value);
    if (country === 'UY') {
      if (d.startsWith('00598')) d = d.slice(5);
      else if (d.startsWith('598') && d.length === 11) d = d.slice(3);
      else if (value.startsWith('+')) return result(value,'Ese prefijo no es de Uruguay.');
      if (d.length === 9 && d.startsWith('09')) d = d.slice(1);
      if (!/^[249][0-9]{7}$/.test(d) || new Set(d).size === 1) return result(value,'Ejemplo de Uruguay: 099 123 456 o 4622 1234.');
      return result(d[0] === '9' ? `+598 ${d.slice(0,2)} ${d.slice(2,5)} ${d.slice(5)}` : `+598 ${d.slice(0,4)} ${d.slice(4)}`);
    }
    if (country === 'BR') {
      if (d.startsWith('0055')) d = d.slice(4);
      else if (d.startsWith('55') && [12,13].includes(d.length)) d = d.slice(2);
      else if (value.startsWith('+')) return result(value,'Ese prefijo no es de Brasil.');
      const local = d.slice(2);
      if (![10,11].includes(d.length) || !ddd.has(Number(d.slice(0,2))) || !(/^(9[0-9]{8}|[2345][0-9]{7})$/.test(local)) || new Set(local).size === 1) return result(value,'Agregá DDD y número. Ejemplo: (55) 99999-1234.');
      return result(`+55 (${d.slice(0,2)}) ${local.slice(0,-4)}-${local.slice(-4)}`);
    }
    if (country === 'OTHER') return value.startsWith('+') && /^[1-9][0-9]{7,14}$/.test(d) && new Set(d).size > 1 ? result('+'+d) : result(value,'Agregá + y el código del país.');
    return result(value,'Elegí el país del teléfono.');
  }
  return {documentNumber, phone};
})();
if (typeof module !== 'undefined') module.exports = BerruttiValidation;
