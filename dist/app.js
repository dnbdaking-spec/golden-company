const toggle=document.querySelector('.menu-toggle');const nav=document.querySelector('nav');toggle.addEventListener('click',()=>{const open=toggle.getAttribute('aria-expanded')!=='true';toggle.setAttribute('aria-expanded',String(open));nav.classList.toggle('open',open);});nav.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{nav.classList.remove('open');toggle.setAttribute('aria-expanded','false');}));const dialog=document.querySelector('dialog');document.querySelectorAll('#apply-button,.nav-apply,.hero-actions a[href="#join"]').forEach(button=>button.addEventListener('click',event=>{event.preventDefault();dialog.showModal();document.body.classList.add('dialog-open');}));document.querySelectorAll('.dialog-close,.dialog-close-button').forEach(b=>b.addEventListener('click',()=>dialog.close()));dialog.addEventListener('close',()=>document.body.classList.remove('dialog-open'));dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});



const applicationForm=document.querySelector('#application-form');
const formError=document.querySelector('#application-error');
applicationForm.noValidate=true;
applicationForm.addEventListener('submit',event=>{
  const invalidFields=[...applicationForm.elements].filter(field=>field.willValidate&&!field.validity.valid);
  if(invalidFields.length){
    event.preventDefault();
    const names=invalidFields.map(field=>(field.labels?.[0]?.textContent||field.name).replace('*','').trim());
    formError.textContent='Please complete or correct: '+names.join(', ')+'. Screenshot links must start with https:// or http://.';
    formError.hidden=false;
    invalidFields[0].scrollIntoView({block:'center'});
    invalidFields[0].focus();
    invalidFields[0].reportValidity();
    return;
  }
  formError.hidden=true;
  document.querySelector('#application-status').textContent='Opening the secure submission page. Complete the spam check there to send your application.';
});
