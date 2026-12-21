/* Regeln-Seite: Regel-Editor + Liste. Ausgelagert aus rules.html, damit die
   CSP kein 'unsafe-inline' in script-src braucht. Daten (FIELDS/OPS/TAGS)
   kommen aus einem <script type="application/json">-Block (id="rules-data"). */
(function () {
  "use strict";
  var T = window.t || function (k) { return k; };

  var dataEl = document.getElementById("rules-data");
  var DATA = {};
  try { DATA = JSON.parse(dataEl ? dataEl.textContent : "{}"); } catch (e) { DATA = {}; }
  var FIELDS = DATA.fields || [];
  var OPS = DATA.ops || [];
  var TAGS = DATA.tags || [];
  var editId = null;

  function fieldLabel(x){var l=T("rules.field."+x);return l==="rules.field."+x?x:l;}
  function opLabel(x){var l=T("rules.op."+x);return l==="rules.op."+x?x:l;}

  function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
  // fetch mit res.ok-Check (common.js): API-Fehler werden als Exception geworfen.
  var api=window.smhApi||function(u,o){return fetch(u,o).then(function(r){return r.json();});};
  function opt(v,l,sel){return '<option value="'+esc(v)+'"'+(sel===v?" selected":"")+'>'+esc(l)+'</option>';}

  function condRow(c){
    c=c||{field:FIELDS[0],op:"equals",value:""};
    var f=FIELDS.map(function(x){return opt(x,fieldLabel(x),c.field);}).join("");
    var o=OPS.map(function(x){return opt(x,opLabel(x),c.op);}).join("");
    var d=document.createElement("div");d.className="cond form-row";
    d.innerHTML='<select class="field cf">'+f+'</select><select class="field co">'+o+'</select>'+
      '<input class="field cv" placeholder="'+esc(T("rules.value"))+'" value="'+esc(c.value)+'" style="flex:1">'+
      '<button class="btn btn-small crm">x</button>';
    d.querySelector(".crm").onclick=function(){d.remove();};
    return d;
  }
  function actRow(a){
    a=a||{type:"add_tag",tag_id:(TAGS[0]||{}).id};
    var t=TAGS.map(function(x){return opt(x.id,(x.icon?x.icon+" ":"")+x.name,String(a.tag_id));}).join("");
    var d=document.createElement("div");d.className="act form-row";
    d.innerHTML='<span class="mono" style="color:var(--self-text-2);align-self:center">'+esc(T("rules.add_tag_label"))+'</span>'+
      '<select class="field av" style="flex:1">'+t+'</select><button class="btn btn-small arm">x</button>';
    d.querySelector(".arm").onclick=function(){d.remove();};
    return d;
  }
  document.getElementById("addCond").onclick=function(){document.getElementById("conds").appendChild(condRow());};
  document.getElementById("addAct").onclick=function(){
    if(!TAGS.length){window.smhToast(T("rules.need_tag_first"),"err");return;}
    document.getElementById("acts").appendChild(actRow());
  };

  function collect(){
    var conds=[].map.call(document.querySelectorAll("#conds .cond"),function(d){
      return {field:d.querySelector(".cf").value,op:d.querySelector(".co").value,value:d.querySelector(".cv").value};
    });
    var acts=[].map.call(document.querySelectorAll("#acts .act"),function(d){
      return {type:"add_tag",tag_id:+d.querySelector(".av").value};
    });
    return {name:document.getElementById("rName").value.trim()||T("rules.default_name"),
      match_type:document.getElementById("rMatch").value,
      priority:+document.getElementById("rPrio").value,
      enabled:document.getElementById("rEnabled").checked,
      conditions:conds,actions:acts};
  }
  function reset(){
    editId=null;document.getElementById("editorTitle").textContent=T("rules.new");
    document.getElementById("rName").value="";document.getElementById("rMatch").value="all";
    document.getElementById("rPrio").value=100;document.getElementById("rEnabled").checked=true;
    document.getElementById("conds").innerHTML="";document.getElementById("acts").innerHTML="";
    document.getElementById("conds").appendChild(condRow());
  }
  document.getElementById("resetBtn").onclick=reset;

  document.getElementById("saveBtn").onclick=function(){
    var body=collect();
    if(!body.conditions.length){window.smhToast(T("rules.need_condition"),"err");return;}
    if(!body.actions.length){window.smhToast(T("rules.need_action"),"err");return;}
    var url=editId?("/api/rules/"+editId):"/api/rules";
    api(url,{method:editId?"PUT":"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
      .then(function(){window.smhToast(T("rules.saved"),"ok");reset();loadRules();})
      .catch(function(e){window.smhToast(T("msg.failed_prefix")+e.message,"err");});
  };

  function summary(r){
    var conds=JSON.parse(r.conditions||"[]").map(function(c){
      return fieldLabel(c.field)+" "+opLabel(c.op)+(c.value?" "+c.value:"");
    }).join(r.match_type==="all"?T("rules.and"):T("rules.or"));
    var acts=JSON.parse(r.actions||"[]").map(function(a){
      var t=TAGS.filter(function(x){return x.id===a.tag_id;})[0];
      return t?("+"+(t.icon?t.icon+" ":"")+t.name):T("rules.tag_fallback");
    }).join(" ");
    return esc(conds||T("rules.no_condition"))+' &rarr; <span style="color:var(--self-teal-bright)">'+esc(acts)+"</span>";
  }
  function loadRules(){
    api("/api/rules").then(function(d){
      var el=document.getElementById("ruleList");
      if(!d.rules.length){el.innerHTML='<p style="color:var(--self-text-2)">'+esc(T("rules.none"))+'</p>';return;}
      el.innerHTML=d.rules.map(function(r){
        return '<div class="rulerow">'+
          '<div><strong>'+esc(r.name)+'</strong> '+(r.enabled?'':'<span class="pill">'+esc(T("rules.inactive"))+'</span>')+
          '<span class="mono" style="color:var(--self-text-3);margin-left:8px">'+esc(T("tags.prio_short"))+' '+r.priority+'</span>'+
          '<div style="color:var(--self-text-2);margin-top:4px;font-size:13px">'+summary(r)+'</div></div>'+
          '<span class="spacer"></span>'+
          '<button class="btn btn-small redit" data-id="'+r.id+'">'+esc(T("rules.edit"))+'</button>'+
          '<button class="btn btn-small rdel" data-id="'+r.id+'">'+esc(T("common.delete"))+'</button></div>';
      }).join("");
      document.querySelectorAll(".rdel").forEach(function(b){b.onclick=function(){
        if(!window.confirm(T("common.delete_confirm"))) return;
        api("/api/rules/"+b.getAttribute("data-id"),{method:"DELETE"}).then(function(){loadRules();window.smhToast(T("rules.deleted"));})
          .catch(function(e){window.smhToast(T("msg.failed_prefix")+e.message,"err");});
      };});
      document.querySelectorAll(".redit").forEach(function(b){b.onclick=function(){
        var r=d.rules.filter(function(x){return String(x.id)===b.getAttribute("data-id");})[0];
        editId=r.id;document.getElementById("editorTitle").textContent=T("rules.edit_title").replace("{name}",r.name);
        document.getElementById("rName").value=r.name;document.getElementById("rMatch").value=r.match_type;
        document.getElementById("rPrio").value=r.priority;document.getElementById("rEnabled").checked=!!r.enabled;
        var cc=document.getElementById("conds");cc.innerHTML="";
        JSON.parse(r.conditions||"[]").forEach(function(c){cc.appendChild(condRow(c));});
        var ac=document.getElementById("acts");ac.innerHTML="";
        JSON.parse(r.actions||"[]").forEach(function(a){ac.appendChild(actRow(a));});
        window.scrollTo({top:0,behavior:"smooth"});
      };});
    });
  }
  document.getElementById("applyBtn").onclick=function(){
    var b=document.getElementById("applyBtn");b.disabled=true;
    api("/api/rules/apply",{method:"POST"}).then(function(j){
      window.smhToast(T("rules.apply_result").replace("{assignments}",j.assignments).replace("{rules}",j.rules),"ok");b.disabled=false;
    }).catch(function(e){b.disabled=false;window.smhToast(T("msg.failed_prefix")+e.message,"err");});
  };
  reset();loadRules();
})();