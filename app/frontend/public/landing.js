var fmt=function(n){return n.toLocaleString('en-IN')};

/* marquee */
(function(){var items=['Offline first','தமிழ் முதல்','Exact whole grams','Reserve protected','Max-min fair','Human decides','SHA-256 audit log','RIDE 2027'];
var html=items.map(function(t){return '<span>'+t+'</span><i>✦</i>'}).join('');
document.getElementById('marquee').innerHTML=html+html;})();

/* features */
var FEATURES=[
 ['Inventory & germination','இருப்பு மற்றும் முளைப்பு','Every seed lot tracked by variety, season and grams — with germination-test results attached, so viability is a recorded fact, not a guess at sowing time.',['lot ledger','viability %','season history']],
 ['Fair allocation','நியாயமான பங்கீடு','The same fraction of every request, with largest-remainder rounding in whole grams. With minimum amounts or packet sizes, an exact max-min method takes over. The split is explainable to anyone standing in the room: reserve first, then fair shares, remainders dealt one gram at a time.',['max-min','largest remainder','whole grams']],
 ['Shortage outlook','பற்றாக்குறை முன்னறிவிப்பு','Projects whether stock will cover the coming season, shown as a range with a 95% interval — honest about uncertainty instead of pretending to a single number.',['95% range','season projection']],
 ['Conservation reserve','பாதுகாப்பு இருப்பு','A protected share of every lot that allocation can never touch. It exists for the year everything else fails — and the software enforces that, even under pressure.',['never allocated','enforced in code']],
 ['Regeneration shortlist','மீள் வளர்ப்பு பட்டியல்','Lots ageing in storage are ranked for grow-out before viability collapses, so rare varieties are multiplied while they are still alive.',['ageing lots','grow-out priority']],
 ['Reports, backup & audit','அறிக்கை மற்றும் தணிக்கை','Printable reports, portable backups, and a SHA-256 hash-chained audit log — every entry sealed to the one before it, so history cannot be quietly rewritten.',['SHA-256 hash chain','backup','reports']]
];
document.getElementById('featList').innerHTML=FEATURES.map(function(f,i){
 return '<div class="row'+(i===0?' open':'')+'"><button aria-expanded="'+(i===0)+'"><span class="num">0'+(i+1)+'</span>'+
 '<span class="ttl">'+f[0]+'<small class="tamil">'+f[1]+'</small></span><span class="plus">+</span></button>'+
 '<div class="body">'+f[2]+'<div class="tags">'+f[3].map(function(t){return '<span class="tag">'+t+'</span>'}).join('')+'</div></div></div>';
}).join('');
document.querySelectorAll('.row > button').forEach(function(b){
 b.addEventListener('click',function(){var r=b.parentElement,open=r.classList.contains('open');
  document.querySelectorAll('.row').forEach(function(x){x.classList.remove('open');x.querySelector('button').setAttribute('aria-expanded','false')});
  if(!open){r.classList.add('open');b.setAttribute('aria-expanded','true')}});
});

/* allocation lab */
var totalEl=document.getElementById('total'),hhEl=document.getElementById('households'),resEl=document.getElementById('reserve');
function runLab(){
 var total=+totalEl.value,hh=+hhEl.value,rp=+resEl.value;
 var reserve=Math.round(total*rp/100),dist=total-reserve;
 var base=Math.floor(dist/hh),rem=dist-base*hh;
 document.getElementById('totalOut').textContent=fmt(total)+' g';
 document.getElementById('hhOut').textContent=hh;
 document.getElementById('resOut').textContent=rp+'%';
 document.getElementById('resGrams').textContent=fmt(reserve)+' g';
 document.getElementById('distGrams').textContent=fmt(dist)+' g';
 document.getElementById('perHh').textContent=fmt(base)+(rem?'–'+fmt(base+1):'')+' g';
 document.getElementById('barsLeft').textContent=hh+' households';
 document.getElementById('barsRight').textContent='Σ = '+fmt(dist)+' g ✓';
 document.getElementById('formula').textContent=
   'reserve = round('+fmt(total)+' × '+rp+'%) = '+fmt(reserve)+' g (protected)   ·   shared = '+fmt(total)+' − '+fmt(reserve)+' = '+fmt(dist)+' g   ·   '+
   fmt(dist)+' ÷ '+hh+' = '+fmt(base)+' g each, remainder '+rem+' g → '+rem+' household'+(rem===1?'':'s')+' receive +1 g (largest remainder). Nothing lost.';
 var max=base+1,bars='';
 for(var i=0;i<hh;i++){var v=base+(i<rem?1:0);var h=max?Math.max(8,v/max*100):8;
  bars+='<div class="bar'+(i<rem?' plus':'')+'" style="height:'+h+'%"></div>';}
 document.getElementById('bars').innerHTML=bars;
}
[totalEl,hhEl,resEl].forEach(function(el){el.addEventListener('input',runLab)});runLab();

/* germination */
var grid=document.getElementById('seedGrid'),cells='';
for(var i=0;i<100;i++)cells+='<i></i>';grid.innerHTML=cells;
var sproutEl=document.getElementById('sprouted');
function runGerm(){var v=+sproutEl.value;
 document.getElementById('sproutOut').textContent=v;
 document.getElementById('germScore').textContent=v;
 grid.querySelectorAll('i').forEach(function(c,i){c.classList.toggle('on',i<v)});
 document.getElementById('germVerdict').textContent=
  v>=85?'Strong lot — share with confidence, sow at normal rate.':
  v>=70?'Usable lot — sow a little denser to compensate.':
  v>=50?'Weak lot — regenerate this season before it fades further.':
  'Failing lot — do not share as seed; shortlist for urgent grow-out.';
}
sproutEl.addEventListener('input',runGerm);runGerm();

/* reveal */
var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting)e.target.classList.add('in')})},{threshold:.15});
document.querySelectorAll('.reveal').forEach(function(el){io.observe(el)});

/* ---- hero canvas: three live views ---- */
var canvas=document.getElementById('heroCanvas'),ctx=canvas.getContext('2d');
var view='alloc',W=0,H=0,t0=performance.now();
var reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function resize(){var d=Math.min(2,window.devicePixelRatio||1),r=canvas.parentElement.getBoundingClientRect();
 W=r.width;H=r.height;canvas.width=W*d;canvas.height=H*d;ctx.setTransform(d,0,0,d,0,0);}
window.addEventListener('resize',resize);resize();

/* deterministic pseudo-random */
function rnd(seed){var x=Math.sin(seed*127.1)*43758.5453;return x-Math.floor(x)}
var seeds=[];for(var i=0;i<150;i++)seeds.push({s:i,bin:i%5,off:rnd(i),sp:.55+rnd(i+99)*.7,sz:2.4+rnd(i+7)*3.4,gold:rnd(i+31)>.45});

function drawAlloc(t){
 var bins=5,gap=14,bx=W*.545,bw=(W*.415-gap*(bins-1))/bins,baseY=H*.82,topY=H*.32;
 var labels=['800 g','800 g','800 g','800 g','RESERVE'],vals=[.68,.68,.68,.68,.68];
 for(var b=0;b<bins;b++){
   var x=bx+b*(bw+gap),h=(baseY-topY)*vals[b]*(0.92+0.08*Math.sin(t/1400+b));
   ctx.fillStyle=b===4?'rgba(232,165,28,.30)':'rgba(76,122,63,.20)';
   ctx.strokeStyle=b===4?'#c97b12':'rgba(23,48,31,.45)';ctx.lineWidth=1.6;
   roundRect(x,baseY-h,bw,h,10);ctx.fill();ctx.stroke();
   if(b===4){ctx.save();ctx.beginPath();roundRect(x,baseY-h,bw,h,10);ctx.clip();
     ctx.strokeStyle='rgba(201,123,18,.5)';for(var k=-4;k<10;k++){ctx.beginPath();ctx.moveTo(x+k*18,baseY);ctx.lineTo(x+k*18+40,baseY-h);ctx.stroke();}ctx.restore();}
   ctx.fillStyle=b===4?'#a8640c':'#33502f';ctx.font='600 12px "IBM Plex Mono"';ctx.textAlign='center';
   ctx.fillText(labels[b],x+bw/2,baseY-14);
   if(b===4)ctx.fillText('🔒',x+bw/2,baseY-h-12);
 }
 var sx=W*.10,sy=H*.34;
 ctx.fillStyle='rgba(23,48,31,.8)';ctx.font='600 12px "IBM Plex Mono"';ctx.textAlign='left';
 ctx.fillText('4,000 g IN STORE',sx-10,sy-58);
 seeds.forEach(function(p){
   var prog=((t/4200)*p.sp+p.off)%1;
   var tx=bx+p.bin*(bw+gap)+bw/2+(rnd(p.s+5)-.5)*bw*.6,ty=baseY-(baseY-topY)*vals[p.bin]-6;
   var mx=(sx+tx)/2,my=Math.min(sy,ty)-H*.16;
   var x=(1-prog)*(1-prog)*sx+2*(1-prog)*prog*mx+prog*prog*tx;
   var y=(1-prog)*(1-prog)*sy+2*(1-prog)*prog*my+prog*prog*ty;
   ctx.save();ctx.translate(x,y);ctx.rotate(prog*4+p.s);
   ctx.fillStyle=p.bin===4?'#e8a51c':(p.gold?'#d99a26':'#5d8a4a');
   ctx.globalAlpha=.35+.65*Math.sin(prog*Math.PI);
   ctx.beginPath();ctx.ellipse(0,0,p.sz,p.sz*1.55,0,0,7);ctx.fill();ctx.restore();
 });
}
function drawGerm(t){
 var baseY=H*.90,cols=14;
 for(var i=0;i<cols;i++){
   var x=W*.52+i*(W*.44/cols),alive=rnd(i+3)>.18;
   var grow=alive?(.55+.45*Math.sin(t/1600+i*.7))*(.5+rnd(i)*.7):.12;
   var h=H*.34*grow;
   ctx.strokeStyle=alive?'#4c7a3f':'#b3a67f';ctx.lineWidth=3;ctx.beginPath();
   ctx.moveTo(x,baseY);ctx.quadraticCurveTo(x+8,baseY-h*.6,x+(rnd(i+9)-.5)*22,baseY-h);ctx.stroke();
   if(alive){ctx.fillStyle='#6da354';
     leaf(x+(rnd(i+9)-.5)*22,baseY-h,-.7,16+rnd(i)*12);leaf(x+(rnd(i+9)-.5)*22,baseY-h,.7,16+rnd(i+2)*12);}
   ctx.fillStyle='#c97b12';ctx.beginPath();ctx.ellipse(x,baseY+4,5,7,0,0,7);ctx.fill();
 }
 ctx.strokeStyle='rgba(23,48,31,.4)';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(W*.5,baseY+14);ctx.lineTo(W*.98,baseY+14);ctx.stroke();
 ctx.fillStyle='#33502f';ctx.font='600 12px "IBM Plex Mono"';ctx.textAlign='left';
 ctx.fillText('GERMINATION 86% — LOT VIABLE',W*.52,H*.30);
}
function leaf(x,y,ang,len){ctx.save();ctx.translate(x,y);ctx.rotate(ang);
 ctx.beginPath();ctx.moveTo(0,0);ctx.quadraticCurveTo(len*.6,-len*.45,len,0);ctx.quadraticCurveTo(len*.6,len*.3,0,0);ctx.fill();ctx.restore();}
function drawShort(t){
 var x0=W*.52,x1=W*.97,y0=H*.34,y1=H*.88;
 function pt(f,off){return[x0+(x1-x0)*f, y0+(y1-y0)*(f*f*.75+f*.18)+off*(f*90+8)]}
 ctx.beginPath();for(var i=0;i<=40;i++){var p=pt(i/40,-1);i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]);}
 for(var j=40;j>=0;j--){var q=pt(j/40,1);ctx.lineTo(q[0],q[1]);}
 ctx.closePath();ctx.fillStyle='rgba(184,92,56,.16)';ctx.fill();
 ctx.beginPath();for(var k=0;k<=40;k++){var m=pt(k/40,0);k?ctx.lineTo(m[0],m[1]):ctx.moveTo(m[0],m[1]);}
 ctx.strokeStyle='#b85c38';ctx.lineWidth=3;ctx.stroke();
 var f=(t/6000)%1,mp=pt(f,0);
 ctx.fillStyle='#b85c38';ctx.beginPath();ctx.arc(mp[0],mp[1],7,0,7);ctx.fill();
 ctx.strokeStyle='rgba(23,48,31,.35)';ctx.lineWidth=1.5;ctx.setLineDash([5,6]);
 ctx.beginPath();ctx.moveTo(x0,y1-40);ctx.lineTo(x1,y1-40);ctx.stroke();ctx.setLineDash([]);
 ctx.fillStyle='#33502f';ctx.font='600 12px "IBM Plex Mono"';ctx.textAlign='left';
 ctx.fillText('SHORTAGE OUTLOOK — 95% RANGE',x0,y0-34);
 ctx.fillText('reserve floor — never crossed',x0,y1-52);
 ctx.fillText('this season → next',x0,y1+26);
}
function roundRect(x,y,w,h,r){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();}
function frame(now){ctx.clearRect(0,0,W,H);var t=reduced?2500:now-t0;
 if(W>720){if(view==='alloc')drawAlloc(t);else if(view==='germ')drawGerm(t);else drawShort(t);}
 else{ /* phone: gentle seed rain behind type */
   seeds.slice(0,70).forEach(function(p){var prog=((t/5200)*p.sp+p.off)%1;
     var x=rnd(p.s+2)*W+Math.sin(t/900+p.s)*14,y=prog*H*.75;
     ctx.save();ctx.translate(x,y);ctx.rotate(p.s+prog*3);ctx.globalAlpha=.5*(1-prog);
     ctx.fillStyle=p.gold?'#d99a26':'#5d8a4a';ctx.beginPath();ctx.ellipse(0,0,p.sz,p.sz*1.55,0,0,7);ctx.fill();ctx.restore();});
 }
 if(!reduced)requestAnimationFrame(frame);}
requestAnimationFrame(frame);
document.querySelectorAll('.viewswitch button').forEach(function(b){
 b.addEventListener('click',function(){view=b.dataset.view;
  document.querySelectorAll('.viewswitch button').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});
  if(reduced)frame(performance.now());});
});
