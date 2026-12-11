document.documentElement.classList.add('has-js');
'use strict';
document.querySelectorAll('[data-reload]').forEach(button => button.addEventListener('click', () => window.location.reload()));
document.querySelectorAll('[data-back]').forEach(button => button.addEventListener('click', () => window.history.back()));
document.querySelectorAll('form[data-confirm]').forEach(form => form.addEventListener('submit', event => {
  if (!window.confirm(form.dataset.confirm)) event.preventDefault();
}));
document.querySelectorAll('[data-confirm-button]').forEach(button => button.addEventListener('click', event => {
  if (!window.confirm(button.dataset.confirmButton)) event.preventDefault();
}));

const count = document.getElementById('set-count');
const container = document.getElementById('pieces-inputs');
if (count && container) {
  const retained = {};
  count.addEventListener('change', () => {
    container.querySelectorAll('input').forEach(input => { retained[input.name] = input.value; });
    container.replaceChildren();
    for (let i = 1; i <= Number(count.value); i++) {
      const label = document.createElement('label');
      label.textContent = Number(count.value) === 1 ? 'Cantidad de llaves' : `Cantidad de llaves del Juego ${i}`;
      const input = document.createElement('input');
      input.type = 'number'; input.min = '1'; input.max = '100'; input.name = `piezas_${i}`;
      input.placeholder = 'Sin confirmar'; input.value = retained[input.name] || '';
      label.appendChild(input); container.appendChild(label);
    }
  });
}

// Cantidad principal primero; el segundo manojo aparece solo si corresponde.
const extraSet = document.getElementById('extra-set');
const extraFields = document.getElementById('extra-set-fields');
if (extraSet && extraFields) {
  const showExtra = () => {
    const visible = extraSet.value === '2';
    extraFields.hidden = !visible;
    extraFields.querySelectorAll('input').forEach(input => { input.disabled = !visible; input.required = visible; });
  };
  extraSet.addEventListener('change', showExtra); showExtra();
}
// Búsqueda local con espera breve; mantiene el foco y evita respuestas atrasadas.
document.querySelectorAll('form[data-live-search]').forEach(form => {
  let timer, controller, sequence = 0;
  const status = form.querySelector('.search-status');
  async function search() {
    if (controller) controller.abort();
    controller = new AbortController();
    const current = ++sequence;
    const url = new URL(form.action || window.location.href);
    url.search = new URLSearchParams(new FormData(form)).toString();
    url.searchParams.delete('pagina');
    if (status) status.textContent = 'Buscando…';
    try {
      const response = await fetch(url, {signal:controller.signal, headers:{'X-Requested-With':'fetch'}});
      if (response.redirected && /\/(login|setup)$/.test(new URL(response.url).pathname)) { window.location.assign(response.url); return; }
      if (!response.ok) throw new Error('search');
      const html = new DOMParser().parseFromString(await response.text(),'text/html');
      const incoming = html.getElementById('search-results');
      const target = document.getElementById('search-results');
      if (current !== sequence) return;
      if (!incoming || !target) throw new Error('search');
      target.replaceChildren(...Array.from(incoming.childNodes));
      history.replaceState(null,'',url.pathname+url.search);
      document.querySelectorAll('[data-history-export]').forEach(link => {
        const exportUrl = new URL(link.href); exportUrl.search = url.search; link.href = exportUrl.href;
      });
      if (status) status.textContent = '';
    } catch (error) {
      if (error.name !== 'AbortError' && current === sequence && status) status.textContent = 'No se pudo buscar. Intentá otra vez.';
    }
  }
  const queue = () => { clearTimeout(timer); if (controller) controller.abort(); ++sequence; timer = setTimeout(search, 280); };
  form.querySelectorAll('input').forEach(input => input.addEventListener('input',queue));
  form.querySelectorAll('select').forEach(select => select.addEventListener('change',queue));
  form.addEventListener('submit',event => { event.preventDefault(); clearTimeout(timer); search(); });
});
const docType = document.getElementById('document-type');
const docNumber = document.getElementById('document-number');
const phoneCountry = document.getElementById('phone-country');
const phoneNumber = document.getElementById('phone-number');
if (docType && docNumber && phoneCountry && phoneNumber) {
  const docError = document.getElementById('document-error');
  const phoneError = document.getElementById('phone-error');
  const placeholders = {UY_CI:'1.234.567-2',BR_CPF:'529.982.247-25',BR_RG:'12.345.678-X',PASSPORT:'AB123456',OTHER:'Número del documento'};
  function apply(input, area, result, format) {
    const message = input.value ? result.error : '';
    input.setCustomValidity(message); area.textContent = message;
    input.setAttribute('aria-invalid',message ? 'true' : 'false');
    if (format && !message && input.value) input.value = result.value;
  }
  function checkDoc(format = false) { apply(docNumber,docError,BerruttiValidation.documentNumber(docType.value,docNumber.value),format); }
  function checkPhone(format = false) { apply(phoneNumber,phoneError,BerruttiValidation.phone(phoneCountry.value,phoneNumber.value),format); }
  docType.addEventListener('change',() => {
    docNumber.placeholder = placeholders[docType.value];
    docNumber.inputMode = ['UY_CI','BR_CPF'].includes(docType.value) ? 'numeric' : 'text'; checkDoc();
  });
  phoneCountry.addEventListener('change',() => {
    phoneNumber.placeholder = {UY:'099 123 456',BR:'(55) 99999-1234',OTHER:'+54 911 1234 5678'}[phoneCountry.value]; checkPhone();
  });
  docNumber.addEventListener('input',() => {
    if (docType.value === 'UY_CI' && /^[0-9.\-\s]*$/.test(docNumber.value)) {
      const d = docNumber.value.replace(/[^0-9]/g,'');
      if (d.length <= 8) docNumber.value = d.slice(0,1)+(d.length>1?'.'+d.slice(1,4):'')+(d.length>4?'.'+d.slice(4,7):'')+(d.length>7?'-'+d[7]:'');
    }
    checkDoc();
  });
  docNumber.addEventListener('blur',() => checkDoc(true));
  phoneNumber.addEventListener('input',() => checkPhone());
  phoneNumber.addEventListener('blur',() => checkPhone(true));
  docType.dispatchEvent(new Event('change')); phoneCountry.dispatchEvent(new Event('change'));
  docNumber.form.addEventListener('submit',event => {
    checkDoc(true); checkPhone(true);
    if (!docNumber.form.checkValidity()) { event.preventDefault(); docNumber.form.reportValidity(); }
  });
}

document.querySelectorAll('form[data-submit-once]').forEach(form => form.addEventListener('submit', event => {
  if (event.defaultPrevented) return;
  const button = form.querySelector('button[type="submit"],button:not([type])');
  if (button) { button.disabled = true; button.textContent = 'Guardando…'; }
}));
