const toggle=document.querySelector('.menu-toggle');const nav=document.querySelector('nav');toggle.addEventListener('click',()=>{const open=toggle.getAttribute('aria-expanded')!=='true';toggle.setAttribute('aria-expanded',String(open));nav.classList.toggle('open',open);});nav.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{nav.classList.remove('open');toggle.setAttribute('aria-expanded','false');}));const dialog=document.querySelector('dialog');document.querySelectorAll('#apply-button,.nav-apply,.hero-actions a[href="#join"]').forEach(button=>button.addEventListener('click',event=>{event.preventDefault();dialog.showModal();document.body.classList.add('dialog-open');}));document.querySelectorAll('.dialog-close,.dialog-close-button').forEach(b=>b.addEventListener('click',()=>dialog.close()));dialog.addEventListener('close',()=>document.body.classList.remove('dialog-open'));dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});



const applicationForm=document.querySelector('#application-form');
const formError=document.querySelector('#application-error');
applicationForm.noValidate=true;
let applicationPending=false;
applicationForm.addEventListener('submit',async event=>{
  event.preventDefault();
  if(applicationPending)return;
  const invalidFields=[...applicationForm.elements].filter(field=>field.willValidate&&!field.validity.valid);
  if(invalidFields.length){
    const names=invalidFields.map(field=>(field.labels?.[0]?.textContent||field.name).replace('*','').trim());
    formError.textContent='Please complete or correct: '+names.join(', ')+'. Screenshot links must start with https:// or http://.';
    formError.hidden=false;
    invalidFields[0].scrollIntoView({block:'center'});
    invalidFields[0].focus();
    invalidFields[0].reportValidity();
    return;
  }
  const status=document.querySelector('#application-status');
  const button=applicationForm.querySelector('button[type="submit"]');
  const originalLabel=button.innerHTML;
  applicationPending=true;
  button.disabled=true;
  button.textContent='Sending application…';
  applicationForm.setAttribute('aria-busy','true');
  formError.hidden=true;
  status.setAttribute('role','status');
  status.textContent='Sending your application. Please keep this page open.';
  const slowNotice=setTimeout(()=>{
    status.textContent='Sending is taking longer than expected. Please keep this page open and do not submit again. You can also contact an officer on Discord.';
  },15000);
  try{
    const payload=Object.fromEntries(new FormData(applicationForm));
    const destination=payload.redirect;
    delete payload.redirect;
    const response=await fetch(applicationForm.action,{
      method:'POST',
      headers:{'Content-Type':'application/json','Accept':'application/json'},
      body:JSON.stringify(payload)
    });
    const result=await response.json();
    if(!response.ok||result.success!==true)throw new Error('Submission was not accepted');
    clearTimeout(slowNotice);
    status.textContent='Application received. Opening your confirmation…';
    window.location.assign(destination);
  }catch(error){
    clearTimeout(slowNotice);
    formError.textContent='We could not confirm that your application was received. Your answers are still here. If you already received confirmation, do not submit again; otherwise retry or contact an officer on Discord.';
    formError.hidden=false;
    status.textContent='Application delivery could not be confirmed.';
    applicationPending=false;
    button.disabled=false;
    button.innerHTML=originalLabel;
    applicationForm.removeAttribute('aria-busy');
  }
});
