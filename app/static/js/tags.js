/* Tags-Seite: Tag anlegen + Liste. Ausgelagert aus tags.html, damit die CSP
   kein 'unsafe-inline' in script-src braucht. */
(function () {
  "use strict";
  var T = window.t || function (k) { return k; };

  function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
  // fetch mit res.ok-Check (common.js): API-Fehler werden als Exception geworfen.
  var api=window.smhApi||function(u,o){return fetch(u,o).then(function(r){return r.json();});};

  function load(){
    api("/api/tags").then(function(d){
      var el=document.getElementById("tagList");
      if(!d.tags.length){el.innerHTML='<p style="color:var(--self-text-2)">'+esc(T("tags.none"))+'</p>';return;}
      el.innerHTML=d.tags.map(function(t){
        return '<div class="tagrow" data-id="'+t.id+'">'+
          '<span class="chip" style="border-color:'+esc(t.color)+';color:'+esc(t.color)+'">'+(t.icon?esc(t.icon)+" ":"")+esc(t.name)+'</span>'+
          '<span class="mono" style="color:var(--self-text-3)">'+esc(T("tags.prio_short"))+' '+t.priority+'</span>'+
          '<span class="spacer"></span>'+
          '<button class="btn btn-small tdel" data-id="'+t.id+'">'+esc(T("common.delete"))+'</button></div>';
      }).join("");
      document.querySelectorAll(".tdel").forEach(function(b){
        b.onclick=function(){
          if(!window.confirm(T("common.delete_confirm"))) return;
          api("/api/tags/"+b.getAttribute("data-id"),{method:"DELETE"}).then(function(){load();window.smhToast(T("tags.deleted"));})
            .catch(function(e){window.smhToast(T("msg.failed_prefix")+e.message,"err");});
        };
      });
    }).catch(function(e){window.smhToast(T("msg.failed_prefix")+e.message,"err");});
  }
  document.getElementById("tAdd").onclick=function(){
    var name=document.getElementById("tName").value.trim();
    if(!name){window.smhToast(T("tags.name_missing"),"err");return;}
    api("/api/tags",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({name:name,icon:document.getElementById("tIcon").value,
        color:document.getElementById("tColor").value,priority:+document.getElementById("tPrio").value})})
      .then(function(){
        document.getElementById("tName").value="";document.getElementById("tIcon").value="";
        window.smhToast(T("tags.added"),"ok");load();
      }).catch(function(e){window.smhToast(e.message,"err");});
  };
  load();
})();