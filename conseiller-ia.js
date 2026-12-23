/* Conseiller IA : écran de discussion commun à l'accueil, aux favoris et aux actus (FR + EN).
   Le Worker (snowfinder-ia) porte le prompt, la clé API et l'appel à Claude. */
(function(){
  var WORKER_URL = "https://snowfinder-ia.camillechouet.workers.dev";
  var EN = (document.documentElement.lang || "").indexOf("en") === 0;
  var STORE = "sf_ia_chats_v1";
  var T = EN ? {
    hello:"Hi! I'm the ski resort advisor 🏔️ Describe your ideal holiday (who, level, budget, atmosphere, village…) or ask me anything about skiing: I search 700+ resorts and their villages, then point you to their pages.",
    starters:["Family, not too expensive, reliable snow, sunny village, anywhere but the Pyrenees","What is the best value for money in the Alps?","Is the village of Val d'Isère sunny in the evening?"],
    follow:["Compare these resorts","A cheaper option?","Which village should I stay in?","What can we do without skis?"],
    waits:["Searching the resorts…","Comparing the villages…","Checking the details…"],
    fresh:"New chat", past:"My chats", none:"No saved chat yet.", del:"Delete", back:"Back to the chat",
    mic:"Dictate", micErr:"The microphone is not available", stop:"Stop", send:"Send", stopped:"Answer stopped.",
    err:"Connection problem, shall we try again? 🙏", retry:"↻ Try again",
    web:"🔎 Still searching to give you a precise answer…", webNone:"I found nothing reliable online on this point.",
    webErr:"I could not complete this with an online search, but you have the main points above.",
    page:"page", here:"here", fav:"Add to favourites", cmp:"Add to compare",
    favOn:"⭐ Added to favourites", favOff:"Removed from favourites", cmpOn:"⚖️ Added to compare", cmpOff:"Removed from compare",
    ph:"Ask your question…",
    note:"Your chats are saved on this device only."
  } : {
    hello:"Salut ! Je suis le conseiller des stations de ski 🏔️ Décris-moi ton séjour idéal (qui, niveau, budget, ambiance, village…) ou pose-moi n'importe quelle question sur le ski : je cherche dans les 700+ stations et leurs secteurs, puis je te renvoie vers les fiches.",
    starters:["Famille, pas trop cher, neige garantie, village au soleil, tout sauf les Pyrénées","Quel est le meilleur rapport qualité-prix des Alpes ?","Le village de Val d'Isère est-il ensoleillé le soir ?"],
    follow:["Compare ces stations","Une option moins chère ?","Dans quel village loger ?","Que faire sans les skis ?"],
    waits:["Je cherche dans les stations…","Je compare les secteurs…","Je vérifie les détails…"],
    fresh:"Nouvelle discussion", past:"Mes discussions", none:"Aucune discussion enregistrée.", del:"Supprimer", back:"Revenir à la discussion",
    mic:"Dicter", micErr:"Le micro n'est pas disponible", stop:"Arrêter", send:"Envoyer", stopped:"Réponse arrêtée.",
    err:"Petit souci de connexion, on réessaie ? 🙏", retry:"↻ Réessayer",
    web:"🔎 Je recherche encore pour te répondre précisément…", webNone:"Je n'ai rien trouvé de fiable en ligne sur ce point.",
    webErr:"Je n'ai pas réussi à compléter par une recherche en ligne, mais tu as déjà l'essentiel ci-dessus.",
    page:"fiche", here:"ici", fav:"Ajouter aux favoris", cmp:"Ajouter au comparateur",
    favOn:"⭐ Ajouté aux favoris", favOff:"Retiré des favoris", cmpOn:"⚖️ Ajouté au comparateur", cmpOff:"Retiré du comparateur",
    ph:"Pose ta question…",
    note:"Tes discussions sont gardées sur cet appareil uniquement."
  };

  var CSS = `.iac-pays-add{display:inline-flex;align-items:center;gap:6px;margin-top:8px;padding:6px 11px;background:#fff;border:1.5px solid var(--blue-mid,#3a7db8);border-radius:20px;font-family:"DM Sans",sans-serif;font-size:.78rem;font-weight:700;color:var(--blue-mid,#3a7db8);cursor:pointer}
.iac-pays-add svg{width:20px;height:13px;border-radius:2px;box-shadow:0 0 0 1px rgba(0,0,0,.12)}
.iac-chat{display:flex;flex-direction:column;gap:14px;padding-bottom:8px}
.iac-row{display:flex;gap:9px;align-items:flex-start;animation:iacRise .3s ease}
.iac-row.user{flex-direction:row-reverse}
.iac-avatar{width:28px;height:28px;border-radius:50%;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-size:.9rem}
.iac-avatar.ia{background:linear-gradient(135deg,var(--blue-mid),var(--blue-dark));color:#fff}
.iac-avatar.user{background:var(--wood-pale);border:1.5px solid var(--wood-light)}
.iac-bubble{max-width:80%;padding:10px 13px;border-radius:16px;font-size:.86rem;line-height:1.5}
.iac-bubble.ia{background:var(--blue-light);color:var(--text);border-top-left-radius:4px}
.iac-bubble.user{background:var(--blue-dark);color:#fff;border-top-right-radius:4px}
.iac-crit-bar{display:flex;flex-wrap:wrap;gap:6px;margin-left:37px}
.iac-crit-chip{font-size:.66rem;font-weight:700;background:#fff;border:1.5px solid var(--blue-mid);color:var(--blue-dark);padding:3px 9px;border-radius:20px}
.iac-cards{margin-left:37px;display:flex;flex-direction:column;gap:10px}
.iac-cards .ia-result-card{margin-bottom:0}
.iac-card-actions{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;padding-top:10px;border-top:1px solid var(--wood-light)}
.iac-card-btn{flex:1;min-width:44%;padding:7px 8px;border-radius:9px;border:1.5px solid var(--wood-light);background:#fff;font-family:"DM Sans",sans-serif;font-size:.7rem;font-weight:700;cursor:pointer;color:var(--text-mid);display:flex;align-items:center;justify-content:center;gap:4px;transition:all .15s;text-decoration:none}
.iac-card-btn:hover{border-color:var(--blue-mid);color:var(--blue-dark)}
.iac-card-btn.active{background:var(--blue-dark);border-color:var(--blue-dark);color:#fff}
.iac-card-btn.active-compare{background:var(--navy,#0d3a6e);border-color:var(--navy,#0d3a6e);color:#fff}
.iac-card-btn.booking{background:#003580;border-color:#003580;color:#fff}
.iac-card-btn.fiche{background:var(--wood-pale)}
.iac-stname{color:var(--blue-dark);font-weight:800;font-size:1.06em;background:linear-gradient(transparent 62%,rgba(212,160,23,.35) 62%);padding:0 2px;border-radius:2px}
.iac-stfiche{white-space:nowrap;font-size:.84em;color:var(--text-mid)}
.iac-stfiche a{font-weight:800;color:#7a5200;background:#fff6dc;border:1.5px solid #d4a017;border-radius:999px;padding:1px 9px;text-decoration:none;margin:0 2px}
.iac-stfiche a:hover{background:#d4a017;color:#fff}
.iac-ic{border:1.5px solid #d4a017;background:#fff;padding:1px 5px;margin:0 1px;font-size:1.05em;line-height:1.25;cursor:pointer;border-radius:8px;transition:all .15s}
.iac-ic:hover{background:#fff6dc;transform:scale(1.08)}
.iac-ic.on{background:#ffe9a8;box-shadow:0 0 0 2px #d4a017}
.iac-bubble-err{background:#fdeeee!important;color:#a33!important;border:1px solid #f0c8c8}
.iac-compare-note{margin-left:37px;background:#fff;border:1.5px dashed var(--blue-mid);border-radius:12px;padding:10px 12px;font-size:.78rem;color:var(--text-mid);line-height:1.5}
.iac-compare-note b{color:var(--blue-dark)}
.iac-chips{margin-left:37px;display:flex;flex-wrap:wrap;gap:7px}
.iac-chip{padding:7px 13px;border-radius:18px;border:1.5px solid var(--border);background:#fff;font-family:"DM Sans",sans-serif;font-size:.78rem;cursor:pointer;color:var(--text-mid);font-weight:500;transition:all .15s}
.iac-chip:hover{background:var(--blue-light);border-color:var(--blue-mid);color:var(--blue-dark)}
.iac-typing{display:flex;gap:4px;padding:4px 2px}
.iac-typing span{width:6px;height:6px;border-radius:50%;background:var(--blue-mid);opacity:.5;animation:iacBlink 1.2s infinite}
.iac-typing span:nth-child(2){animation-delay:.2s}
.iac-typing span:nth-child(3){animation-delay:.4s}
.iac-inputbar{position:sticky;bottom:0;background:#fff;border-top:1.5px solid var(--wood-light);padding:10px 0 2px;display:flex;gap:8px;align-items:flex-end;margin-top:14px}
.iac-textarea{flex:1;border:2px solid var(--wood-light);border-radius:14px;padding:9px 12px;font-family:"DM Sans",sans-serif;font-size:.86rem;color:var(--text);resize:none;max-height:90px;line-height:1.4}
.iac-textarea:focus{outline:none;border-color:var(--blue-mid)}
.iac-send{background:linear-gradient(135deg,var(--blue-mid),var(--blue-dark));color:#fff;border:none;width:40px;height:40px;border-radius:12px;font-size:1rem;cursor:pointer;flex-shrink:0;display:flex;align-items:center;justify-content:center}
.iac-send:active{transform:scale(.94)}
.iac-toast{position:fixed;bottom:80px;left:50%;transform:translateX(-50%) translateY(10px);background:var(--navy,#0d3a6e);color:#fff;padding:9px 18px;border-radius:20px;font-size:.8rem;font-weight:600;opacity:0;pointer-events:none;transition:all .25s;z-index:600;white-space:nowrap}
.iac-toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
@keyframes iacRise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}
@keyframes iacBlink{0%,80%,100%{opacity:.25}40%{opacity:.9}}
.ia-panel-overlay .ia-panel{display:flex;flex-direction:column;overflow:hidden;height:90vh;max-height:90vh;width:100%}
#iaPanel .ia-panel-header{flex-shrink:0;gap:6px;padding:12px 14px}
#iaPanel .ia-panel-title{white-space:nowrap;font-size:1.1rem}
#iaPanel .ia-panel-header .sf-pays-sum{margin-right:0}
#iaPanel .iac-hbtn,#iaPanel .ia-panel-close{width:36px;height:36px;border-radius:50%;border:none;background:var(--blue-light);color:var(--blue-dark);font-size:1rem;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;padding:0}
#iaPanel .iac-hbtn:first-of-type{margin-left:auto}
#iaPanel .sf-pays-sum:not([hidden]) ~ .iac-hbtn:first-of-type{margin-left:0}
#iaPanel .ia-body{flex:1;min-height:0;display:flex;flex-direction:column;padding:0 14px 8px!important}
#iaPanel .iac-chat{flex:1;min-height:0;overflow-y:auto;overscroll-behavior:contain;padding:14px 0}
#iaPanel .iac-chat>*{flex-shrink:0}
#iaPanel .iac-inputbar{position:static;margin-top:0;flex-shrink:0;gap:7px;padding-top:9px}
#iaPanel .iac-textarea{font-size:16px;min-width:0;max-height:130px}
#iaPanel .iac-send,#iaPanel .iac-mic{width:44px;height:44px;border-radius:50%;flex-shrink:0}
#iaPanel .iac-mic{border:1.5px solid var(--border);background:#fff;font-size:1.15rem;cursor:pointer}
#iaPanel .iac-mic.on{background:#fdeeee;border-color:#d9534f;animation:iacBlink 1.2s infinite}
#iaPanel .iac-bubble{overflow-wrap:anywhere}
.ia-panel-overlay{z-index:1200!important}
.iac-toast{z-index:1300!important}
.iac-hist-item{display:flex;gap:8px;align-items:stretch}
.iac-hist-open{flex:1;min-width:0;text-align:left;border:1.5px solid var(--border);background:#fff;border-radius:12px;padding:10px 12px;font-family:"DM Sans",sans-serif;font-size:.85rem;color:var(--text);cursor:pointer}
.iac-hist-open small{display:block;color:var(--text-light);font-size:.7rem;margin-top:2px}
.iac-hist-open.cur{border-color:var(--blue-mid);background:var(--blue-light)}
.iac-hist-del{border:1.5px solid var(--border);background:#fff;border-radius:12px;width:44px;cursor:pointer}
.iac-hist-title{font-family:"DM Serif Display",serif;font-size:1.15rem;color:var(--text)}
.iac-hist-note{font-size:.72rem;color:var(--text-light)}
@media(max-width:700px){
  .ia-panel-overlay .ia-panel{height:100%;max-height:100%;max-width:none;border-radius:0;transition:transform .25s ease;padding-bottom:env(safe-area-inset-bottom)}
  #iaPanel .ia-panel-handle{display:none}
  #iaPanel .ia-panel-header{padding-top:calc(10px + env(safe-area-inset-top))}
  #iaPanel .iac-avatar{display:none}
  #iaPanel .iac-bubble{max-width:100%;font-size:.93rem}
  #iaPanel .iac-bubble.user{max-width:85%}
  #iaPanel .iac-chips{margin-left:0}
}`;

  var HISTORY = [], chatId = null, busy = null, rec = null, histOpen = false;

  function el(html){ var d=document.createElement("div"); d.innerHTML=html.trim(); return d.firstChild; }
  function byId(id){ return document.getElementById(id); }
  function escapeHtml(s){ return String(s||"").replace(/[&<>"']/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function chatEl(){ return byId("iacChat"); }
  function nearBottom(){ var c=chatEl(); return c.scrollHeight-c.scrollTop-c.clientHeight < 90; }
  function scrollBottom(){ var c=chatEl(); c.scrollTop=c.scrollHeight; }
  function showToast(msg){
    var t=byId("iacToast"); if(!t) return;
    t.textContent=msg; t.classList.add("show");
    clearTimeout(window._iacToastT);
    window._iacToastT=setTimeout(function(){ t.classList.remove("show"); },1800);
  }

  /* ── Discussions enregistrées sur l'appareil ── */
  function loadAll(){ try{ var a=JSON.parse(localStorage.getItem(STORE)||"[]"); return Array.isArray(a)?a:[]; }catch(e){ return []; } }
  function storeAll(a){ try{ localStorage.setItem(STORE, JSON.stringify(a.slice(0,20))); }catch(e){} }
  function save(id, history){
    if(!history.length) return;
    var all=loadAll().filter(function(c){ return c.id!==id; });
    all.unshift({ id:id, lang:EN?"en":"fr", t:Date.now(), title:history[0].content.slice(0,70), history:history.slice(-40) });
    storeAll(all);
  }
  function mine(){ return loadAll().filter(function(c){ return c.lang===(EN?"en":"fr"); }); }

  /* ── Affichage ── */
  function renderReply(text){
    var h=escapeHtml(text).replace(/\*\*([^*]+)\*\*/g,"<b>$1</b>").replace(/^\s*[-•] +/gm,"• ").replace(/^#{1,4} +(.*)$/gm,"<b>$1</b>").replace(/\n/g,"<br>");
    return h.replace(/\{\{\s*(\d+)\s*\|\s*([^}]*?)\s*\}\}/g,function(all,id,name){
      var fav=(typeof isFav==="function" && isFav(+id)), cmp=(typeof isInCompare==="function" && isInCompare(+id));
      return '<b class="iac-stname">'+name+'</b> <span class="iac-stfiche">('+T.page+' <a href="index.html?station='+id+'">'+T.here+'</a> '+
        '<button type="button" class="iac-ic'+(fav?' on':'')+'" data-fav="'+id+'" title="'+T.fav+'" aria-label="'+T.fav+'">⭐</button> '+
        '<button type="button" class="iac-ic'+(cmp?' on':'')+'" data-cmp="'+id+'" title="'+T.cmp+'" aria-label="'+T.cmp+'">⚖️</button>)</span>';
    });
  }
  // masque une balise {{id|Nom}} ou [[WEB: …]] encore incomplète pendant l'écriture
  function renderPartial(text){ return renderReply(text.replace(/\{\{[^}]*$/,"").replace(/\[\[[^\]]*$/,"").replace(/\[\[\s*WEB[^\]]*\]\]/gi,"")); }

  function userBubble(text){ chatEl().appendChild(el('<div class="iac-row user"><div class="iac-avatar user">🙂</div><div class="iac-bubble user">'+escapeHtml(text)+'</div></div>')); }
  function iaRow(html, isErr){
    var row=el('<div class="iac-row ia"><div class="iac-avatar ia">✨</div><div class="iac-bubble ia'+(isErr?' iac-bubble-err':'')+'"></div></div>');
    row.querySelector(".iac-bubble").innerHTML=html; chatEl().appendChild(row); return row;
  }
  function clearChips(){ chatEl().querySelectorAll(".iac-chips").forEach(function(x){ x.remove(); }); }
  function chips(list, onPick){
    var w=el('<div class="iac-chips"></div>');
    list.forEach(function(c){
      var b=el('<button type="button" class="iac-chip"></button>'); b.textContent=c;
      b.addEventListener("click",function(){ onPick ? onPick(c) : send(c); });
      w.appendChild(b);
    });
    chatEl().appendChild(w);
  }
  function followUps(){
    var last=HISTORY[HISTORY.length-1];
    if(last && last.role==="assistant" && /\{\{\s*\d+\s*\|/.test(last.content)) chips(T.follow);
  }
  function redraw(){
    histOpen=false; chatEl().innerHTML="";
    var bar=document.querySelector("#iaPanel .iac-inputbar"); if(bar) bar.style.display="";
    if(!HISTORY.length){ iaRow(T.hello); chips(T.starters); chatEl().scrollTop=0; return; }
    HISTORY.forEach(function(m){ m.role==="user" ? userBubble(m.content) : iaRow(renderReply(m.content)); });
    followUps(); scrollBottom();
  }
  function showHistory(){
    if(histOpen){ redraw(); return; }
    stop(); histOpen=true;
    var c=chatEl(); c.innerHTML="";
    document.querySelector("#iaPanel .iac-inputbar").style.display="none";
    c.appendChild(el('<div class="iac-hist-title">'+T.past+'</div>'));
    var list=mine();
    if(!list.length) c.appendChild(el('<div class="iac-hist-note">'+T.none+'</div>'));
    list.forEach(function(chat){
      var row=el('<div class="iac-hist-item"><button type="button" class="iac-hist-open'+(chat.id===chatId?' cur':'')+'"></button><button type="button" class="iac-hist-del" title="'+T.del+'" aria-label="'+T.del+'">🗑</button></div>');
      var open=row.firstChild;
      open.textContent=chat.title;
      open.appendChild(el('<small>'+new Date(chat.t).toLocaleDateString(EN?"en-GB":"fr-FR",{day:"numeric",month:"long"})+'</small>'));
      open.addEventListener("click",function(){ chatId=chat.id; HISTORY=chat.history.slice(); redraw(); });
      row.lastChild.addEventListener("click",function(){
        storeAll(loadAll().filter(function(x){ return x.id!==chat.id; }));
        if(chat.id===chatId) reset();
        histOpen=false; showHistory();
      });
      c.appendChild(row);
    });
    chips([T.back], function(){ redraw(); });
    c.appendChild(el('<div class="iac-hist-note">'+T.note+'</div>'));
    c.scrollTop=0;
  }
  function reset(){ HISTORY=[]; chatId="c"+Date.now(); }
  function newChat(){ stop(); reset(); redraw(); }

  /* ── Appels au Worker ── */
  // Filtre pays : note de contexte ajoutée au dernier message envoyé (jamais affichée)
  function payload(history, extra){
    var ctx=(window.SFPays && SFPays.iaContext) ? SFPays.iaContext() : "";
    var msgs=history.slice(), last=msgs[msgs.length-1];
    if(ctx && last && last.role==="user") msgs[msgs.length-1]={ role:"user", content:ctx+"\n\n"+last.content };
    var body={ messages:msgs, pays:(window.SFPays && SFPays.get)?SFPays.get():[] };
    for(var k in extra) body[k]=extra[k];
    return { method:"POST", headers:{ "Content-Type":"application/json" }, body:JSON.stringify(body) };
  }
  // Streaming SSE : {t:"d",v:texte} … {t:"done",v:{reply,station_ids,web_query}}
  async function callStream(history, signal, onDelta){
    var opt=payload(history,{ phase:"site" }); opt.signal=signal;
    var res=await fetch(WORKER_URL,opt), ct=res.headers.get("content-type")||"";
    if(!res.ok || ct.indexOf("text/event-stream")<0){
      var d0=await res.json().catch(function(){ return {}; });
      if(d0 && d0.reply) return d0;
      throw new Error((d0 && d0.error) || ("HTTP "+res.status));
    }
    var reader=res.body.getReader(), dec=new TextDecoder(), buf="", final=null;
    for(;;){
      var chunk=await reader.read();
      if(chunk.done) break;
      buf+=dec.decode(chunk.value,{stream:true});
      var i;
      while((i=buf.indexOf("\n\n"))>=0){
        var block=buf.slice(0,i); buf=buf.slice(i+2);
        var line=block.split("\n").filter(function(l){ return l.indexOf("data:")===0; })[0];
        if(!line) continue;
        var ev; try{ ev=JSON.parse(line.slice(5)); }catch(e){ continue; }
        if(ev.t==="d") onDelta(ev.v);
        else if(ev.t==="done") final=ev.v;
        else if(ev.t==="err") throw new Error(ev.v);
      }
    }
    if(!final) throw new Error("incomplete");
    return final;
  }
  async function callWeb(history, signal, query){
    var opt=payload(history,{ phase:"web", web_query:query }); opt.signal=signal;
    var res=await fetch(WORKER_URL,opt), data=await res.json();
    if(!res.ok || data.error) throw new Error(data.error || ("HTTP "+res.status));
    return data;
  }
  // Stations proposées mais dans un pays non coché : bouton pour ajouter le pays
  function paysHint(ids){
    if(!window.SFPays || !SFPays.split || !ids.length || typeof DATA==="undefined") return;
    var list=SFPays.split(ids.map(function(id){ return DATA.find(function(s){ return s.id===id; }); }).filter(Boolean)).hidden;
    if(!list.length) return;
    var cs=SFPays.countriesOf(list);
    var row=iaRow(escapeHtml(list.map(function(s){ return s.name; }).join(", "))+(EN
      ? " : in "+SFPays.joinNames(cs)+", not selected in your filter.<br>"
      : (list.length>1?" : stations situées":" : station située")+" en "+SFPays.joinNames(cs)+", pays non sélectionné"+(cs.length>1?"s":"")+" dans ton filtre.<br>"));
    cs.forEach(function(c){
      var b=el('<button type="button" class="iac-pays-add"></button>');
      b.innerHTML=SFPays.flag(c)+(EN?"Add ":"Ajouter ")+SFPays.name(c);
      b.addEventListener("click",function(){
        SFPays.add(c); b.disabled=true; b.innerHTML=SFPays.flag(c)+SFPays.name(c)+" ✓";
        showToast(EN?"Country added: ask again to include it":"Pays ajouté : repose ta question pour le prendre en compte");
      });
      row.querySelector(".iac-bubble").appendChild(b);
    });
  }

  function setBusy(ctrl){
    busy=ctrl;
    var b=byId("iacSendBtn");
    b.textContent=ctrl?"■":"➤";
    b.setAttribute("aria-label", ctrl?T.stop:T.send);
  }
  function stop(){ if(busy) busy.abort(); }

  async function send(preset){
    if(busy) return;
    var input=byId("iacInput"), text=String(preset||input.value||"").trim();
    if(!text) return;
    if(histOpen) redraw();
    if(rec) rec.abort();
    if(!preset){ input.value=""; grow(); }
    if(!HISTORY.length) chatEl().innerHTML="";
    clearChips();
    // la discussion est figée : changer de discussion pendant la réponse ne mélange rien
    var history=HISTORY, id=chatId, ctrl=new AbortController();
    setBusy(ctrl);
    userBubble(text); history.push({ role:"user", content:text }); save(id,history);
    var row=iaRow('<div class="iac-typing"><span></span><span></span><span></span></div><div class="iac-wait" style="font-size:.72rem;color:var(--text-light);margin-top:4px"></div>');
    var bubble=row.querySelector(".iac-bubble"), ti=0, streamText="", webRow=null;
    scrollBottom();
    var timer=setInterval(function(){ var w=bubble.querySelector(".iac-wait"); if(w && ti<T.waits.length) w.textContent=T.waits[ti++]; },3500);
    try{
      var result=await callStream(history, ctrl.signal, function(d){
        var follow=nearBottom();
        streamText+=d; clearInterval(timer);
        bubble.innerHTML=renderPartial(streamText);
        if(follow) scrollBottom();
      });
      clearInterval(timer);
      bubble.innerHTML=renderReply(result.reply||"…");
      history.push({ role:"assistant", content:result.reply||"…" }); save(id,history);
      paysHint(result.station_ids||[]);
      if(result.web_query){
        webRow=iaRow('<span class="iac-search">'+T.web+'</span>');
        try{
          var more=await callWeb(history, ctrl.signal, result.web_query);
          webRow.querySelector(".iac-bubble").innerHTML=renderReply(more.reply||T.webNone);
          if(more.reply){ history.push({ role:"assistant", content:more.reply }); save(id,history); }
        }catch(e2){
          if(ctrl.signal.aborted) webRow.remove();
          else webRow.querySelector(".iac-bubble").textContent=T.webErr;
        }
      }
      if(HISTORY===history) followUps();
    }catch(err){
      clearInterval(timer);
      var partial=streamText.replace(/\{\{[^}]*$/,"").replace(/\[\[[^\]]*$/,"").trim();
      if(ctrl.signal.aborted && partial){
        bubble.innerHTML=renderReply(partial+" …");
        history.push({ role:"assistant", content:partial+" …" }); save(id,history);
      } else {
        // pas de réponse : la question sort de l'historique envoyé, on peut la renvoyer
        history.pop();
        if(history.length) save(id,history); else storeAll(loadAll().filter(function(c){ return c.id!==id; }));
        if(ctrl.signal.aborted){ bubble.textContent=T.stopped; if(HISTORY===history && !input.value){ input.value=text; grow(); } }
        else {
          console.error("Conseiller IA:",err);
          bubble.classList.add("iac-bubble-err"); bubble.textContent=T.err;
          if(HISTORY===history) chips([T.retry], function(){ row.previousElementSibling.remove(); row.remove(); clearChips(); send(text); });
        }
      }
    }
    if(busy===ctrl) setBusy(null);
    if(nearBottom()) scrollBottom();
  }
  window.iacSend=function(){ busy ? stop() : send(); };

  function grow(){ var t=byId("iacInput"); t.style.height="auto"; t.style.height=Math.min(t.scrollHeight+4,130)+"px"; }

  /* ── Dictée vocale (si le navigateur la propose) ── */
  function addMic(bar){
    var SR=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!SR) return;
    var b=el('<button type="button" class="iac-mic" title="'+T.mic+'" aria-label="'+T.mic+'">🎤</button>');
    bar.insertBefore(b, byId("iacSendBtn"));
    b.addEventListener("click",function(){
      if(rec){ rec.stop(); return; }
      var input=byId("iacInput"), before=input.value.trim();
      var r=new SR(); r.lang=EN?"en-GB":"fr-FR"; r.interimResults=true; r.continuous=false;
      r.onresult=function(e){
        var s=""; for(var i=0;i<e.results.length;i++) s+=e.results[i][0].transcript;
        input.value=(before?before+" ":"")+s; grow();
      };
      r.onerror=function(e){ if(e.error!=="aborted" && e.error!=="no-speech") showToast(T.micErr); };
      r.onend=function(){ rec=null; b.classList.remove("on"); };
      try{ r.start(); rec=r; b.classList.add("on"); }catch(e){ showToast(T.micErr); }
    });
  }

  // Sur téléphone, l'écran suit la hauteur visible (clavier ouvert compris)
  function fit(){
    var o=byId("iaPanelOverlay"), v=window.visualViewport;
    if(v && window.innerWidth<=700 && o.classList.contains("open")){ o.style.height=v.height+"px"; o.style.top=v.offsetTop+"px"; o.style.bottom="auto"; }
    else { o.style.height=o.style.top=o.style.bottom=""; }
  }

  var overlay=byId("iaPanelOverlay");
  if(!overlay) return;
  document.head.appendChild(el("<style></style>")).textContent=CSS;
  var close=overlay.querySelector(".ia-panel-close");
  var bHist=el('<button type="button" class="iac-hbtn" title="'+T.past+'" aria-label="'+T.past+'">🕘</button>');
  var bNew=el('<button type="button" class="iac-hbtn" title="'+T.fresh+'" aria-label="'+T.fresh+'">✏️</button>');
  close.parentNode.insertBefore(bHist,close); close.parentNode.insertBefore(bNew,close);
  bHist.addEventListener("click",showHistory);
  bNew.addEventListener("click",newChat);
  var ta=byId("iacInput");
  ta.placeholder=T.ph;
  addMic(ta.parentNode);
  ta.addEventListener("input",grow);
  ta.addEventListener("keydown",function(e){ if(e.key==="Enter" && !e.shiftKey){ e.preventDefault(); if(!busy) send(); } });
  if(window.visualViewport){ visualViewport.addEventListener("resize",fit); visualViewport.addEventListener("scroll",fit); }

  var opened=false;
  window.openIaPanel=function(){
    overlay.classList.add("open"); document.body.style.overflow="hidden"; fit();
    if(!opened){
      opened=true;
      // on reprend la dernière discussion si elle date de moins d'un jour
      var last=mine()[0];
      if(last && Date.now()-last.t<864e5){ chatId=last.id; HISTORY=last.history.slice(); } else reset();
      redraw();
    }
    if(window.innerWidth>700) setTimeout(function(){ ta.focus(); },250);
  };
  window.closeIaPanel=function(){
    if(rec) rec.abort();
    overlay.classList.remove("open"); document.body.style.overflow=""; fit();
  };
  overlay.addEventListener("click",function(e){ if(e.target===overlay) closeIaPanel(); });
  document.addEventListener("keydown",function(e){ if(e.key==="Escape" && overlay.classList.contains("open")) closeIaPanel(); });
  chatEl().addEventListener("click",function(e){
    var b=e.target.closest(".iac-ic"); if(!b) return;
    e.preventDefault();
    var isF=b.hasAttribute("data-fav"), id=+b.getAttribute(isF?"data-fav":"data-cmp"), on=false;
    if(isF){ if(typeof toggleFav==="function") toggleFav(id); on=typeof isFav==="function" && isFav(id); }
    else if(typeof toggleCompareStation==="function") on=toggleCompareStation(id);
    chatEl().querySelectorAll('['+(isF?'data-fav':'data-cmp')+'="'+id+'"]').forEach(function(x){ x.classList.toggle("on",!!on); });
    showToast(isF ? (on?T.favOn:T.favOff) : (on?T.cmpOn:T.cmpOff));
  });
  window.iaGoStation=function(id){ closeIaPanel(); window.location.href="index.html?station="+id; };
})();
