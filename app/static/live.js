// Refresh read-only page regions while keeping scheduling forms and media intact.
async function refreshRegions(){
  if(!document.hidden && document.querySelector('[data-live]')){
    try {
      const response=await fetch(location.href,{cache:'no-store'});
      if(response.ok && !response.redirected){
        const page=new DOMParser().parseFromString(await response.text(),'text/html');
        const fresh=page.querySelectorAll('[data-live]');
        document.querySelectorAll('[data-live]').forEach((region,i)=>{
          if(fresh[i] && !region.querySelector('input:focus:not([type=hidden]),textarea:focus,select:focus') && region.innerHTML!==fresh[i].innerHTML)
            region.replaceChildren(...fresh[i].childNodes);
        });
      }
    }catch{/* Retry on the next cycle when the connection returns. */}
  }
  setTimeout(refreshRegions,3000);
}
setTimeout(refreshRegions,3000);
