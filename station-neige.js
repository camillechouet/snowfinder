// Hauteurs de neige sur les fiches stations, lues dans neige.json (relevés officiels).
// Rien n'est affiché si la station n'est pas couverte ou si le relevé a plus de 4 jours pleins.
(function(){
  var box=document.getElementById('sf-neige'); if(!box) return;
  var nom=box.getAttribute('data-station'), en=document.documentElement.lang==='en';
  fetch('/neige.json',{cache:'no-cache'}).then(function(r){return r.json()}).then(function(d){
    var st=d.stations||{}, r=null, k;
    for(k in st){ if((st[k].couvre||[]).indexOf(nom)>-1){ r=st[k]; break; } }
    if(!r||!r.date) return;
    var age=(Date.now()-new Date(r.date+'T00:00:00').getTime())/864e5;
    if(age>5||age<-1) return;
    var jour=new Date(r.date+'T12:00:00').toLocaleDateString(en?'en-GB':'fr-FR',{day:'numeric',month:'long'});
    box.textContent=(en?'❄️ Snow depth on ':'❄️ Neige relevée le ')+jour+' : '
      +r.haut+' cm '+(en?'at ':'à ')+r.alt_haut+' m, '+r.bas+' cm '+(en?'at ':'à ')+r.alt_bas+' m. '
      +(en?'Source: resort bulletins via Skipass.':'Source : bulletins des stations via Skipass.');
    box.style.display='block';
    var sec=document.getElementById('sf-saison'); if(sec) sec.style.display='block';
  }).catch(function(){});
})();
