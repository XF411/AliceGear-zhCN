// 局部字版的坐标相对清字区，复合标题的各行可分别指定字距、配色和边线。
const assert = require('node:assert/strict')

function paintText(d, l, styles, paint, ss) {
  const parts=l.runs || [{...l, box:l.box || [0,0,l.w,l.h]}]
  assert.equal(parts.map(p=>p.text).join('|'),l.text)
  // 罗马字的姓与名分别对中。先在相同字距下计算两段都能容纳的字号及横向比例。
  let capX=Infinity,capY=Infinity
  if(l.sharedBaseline && parts.length>1) {
    d.save()
    const metrics=[]
    for(const p of parts) {
      const [,,w,h]=p.box, pad=p.pad??.6
      d.font='100px Ui'+p.face
      const all=d.measureText(l.text.replaceAll('|',''))
      const mh=all.actualBoundingBoxAscent+all.actualBoundingBoxDescent
      let min=Infinity,max=-Infinity,pen=0
      for(const ch of p.text) {
        const m=d.measureText(ch)
        if(ch.trim()) {
          min=Math.min(min,pen-m.actualBoundingBoxLeft)
          max=Math.max(max,pen+m.actualBoundingBoxRight)
        }
        pen+=m.width+(p.track??0)
      }
      const mw=max-min,italic=p.slant||0
      capY=Math.min(capY,p.size/100,(h-2*pad)/mh,(w-2*pad)/(mw*.55+mh*italic))
      metrics.push([w-2*pad,mh*italic,mw,p.wide||1.18])
    }
    for(const [space,skew,width,wide]of metrics)
      capX=Math.min(capX,(space-skew*capY)/width,capY*wide)
    d.restore()
  }
  for (const p of parts) {
    if(p.fragments) {
      // 同一行的字之间有手画装饰。按各段字数排进空位，仍由原文逐字消费。
      let offset=0
      for(const [length,box,tilt=0,format={}] of p.fragments) {
        const text=(p.print??p.text).replaceAll('|','').slice(offset,offset+length)
        assert.equal(text.length,length)
        offset+=length
        if(format.nativeStar){
          assert(p.id==='login_banner_349_01#4' && text==='★' && p.mode==='posterPrint')
          continue
        }
        d.save()
        if(tilt) {
          const x=box[0]+box[2]/2,y=box[1]+box[3]/2
          d.translate(x,y)
          d.rotate(tilt*Math.PI/180)
          d.translate(-x,-y)
        }
        paintText(d,{...p,...format,text,print:null,box,w:l.w,h:l.h,fragments:null,runs:null},styles,paint,ss)
        d.restore()
      }
      assert.equal(offset,(p.print??p.text).replaceAll('|','').length)
      continue
    }
    const [x,y,w,h]=p.box
    assert((p.viewport ? x<l.w && x+w>0 && y<l.h && y+h>0 : x>=0 && y>=0 && x+w<=l.w && y+h<=l.h) && w>0 && h>0,l.text)
    d.save()
    d.beginPath()
    d.rect(x,y,w,h)
    d.clip()
    const [ink,edge,weight,skew=0,thickness=.08,shade,glow]=styles[p.style || l.style]
    const italic=p.slant??skew
    const lines=(p.print??p.text).split('|')
    if(p.print) assert(p.text.includes(p.print),p.text)
    const lh=p.leading??h/lines.length
    const outline=p.stroke===undefined?edge:p.stroke
    const bleed=(outline?(p.thick??thickness):0)+(p.rim?p.rim[1]:0)
    const face=p.face || (weight>=780?840:weight>=550?650:450)
    if(p.hand) assert(Object.hasOwn(require('./hands.json'),p.hand),p.text)
    d.font=p.rounded?face+' 100px RHR':p.serif?p.serif+' 100px UiSerif':'100px '+(p.hand?'Hand'+p.hand:'Ui'+face)
    for (let line=0; line<lines.length; ++line) {
      const s=lines[line], glyphs=[]
      let pen=0, top=0, bottom=0, min=Infinity, max=-Infinity
      for (const ch of s) {
        const m=d.measureText(ch)
        if(ch.trim()) {
          min=Math.min(min,pen-m.actualBoundingBoxLeft)
          max=Math.max(max,pen+m.actualBoundingBoxRight)
          top=Math.max(top,m.actualBoundingBoxAscent)
          bottom=Math.max(bottom,m.actualBoundingBoxDescent)
        }
        const factor=(p.shrink||{})[ch]||1
        glyphs.push([ch,pen,m.width,factor])
        pen+=m.width*factor+(p.track??0)
      }
      if(!s.trim()) continue
      if (l.sharedBaseline) {
        // 同一行罗马字按共同升部、降部居中。姓含 g/y 时也与名共用基线。
        const metrics=d.measureText(l.text.replaceAll('|',''))
        top=Math.max(top,metrics.actualBoundingBoxAscent)
        bottom=Math.max(bottom,metrics.actualBoundingBoxDescent)
      }
      if(p.indentFull && s.startsWith('　')) min=0
      const mw=max-min,mh=top+bottom
      const pad=p.pad??.6
      const sy=Math.min(capY,(p.size||300)/100,(lh-pad*2)/(mh+bleed*200+(shade?4:0)),(w-pad*2)/(mw*.45+bleed*200+mh*italic))
      const sx=Math.min(capX,(w-pad*2-sy*italic*mh)/(mw+bleed*200),sy*(p.wide||1.18))
      assert(sx>0 && sy>0 && [450,650,840,900].includes(face),s)
      const start=p.left?x+pad+sx*bleed*100+italic*sy*mh/2:x+(w-mw*sx)/2
      d.save()
      d.translate(start,y+(h-lines.length*lh)/2+lh*(line+.5)+(p.dy||0)-(shade?sy*2:0))
      if(p.rise) d.translate(0,p.rise/2)
      d.transform(sx,-(p.rise||0)/mw,-italic*sy,sy,0,0)
      const by=(top-bottom)/2
      d.lineJoin=p.square?'miter':'round'
      if(p.square) d.miterLimit=1.45
      if(glow || p.haloColor) { d.shadowBlur=(p.halo??lh*.1)*ss; d.shadowColor='#'+(p.haloColor||glow) }
      const draw=([ch,u,advance,factor],fn,y0)=>{
        if(ch===p.mirror) {
          d.save()
          d.translate(2*(u-min)+advance,0)
          d.scale(-1,1)
          d[fn](ch,u-min,by+y0)
          d.restore()
          return
        }
        if(p.pen) {
          const seed=ch.codePointAt(0)+Math.round(u)+line*47
          const drift=p.drift??1
          d.save()
          d.translate(u-min+advance/2,Math.sin(seed*7)*3.1*drift)
          d.rotate(.041*Math.cos(seed*5)*drift)
          d.scale(1+.045*Math.sin(seed*3)*drift,1+.04*Math.sin(seed)*drift)
          d[fn](ch,-advance/2,by+y0)
          d.restore()
          return
        }
        if(factor===1) return d[fn](ch,u-min,by+y0)
        d.save()
        d.translate(u-min,0)
        d.scale(factor,factor)
        d[fn](ch,0,by+y0)
        d.restore()
      }
      const stroke=(color,width,y0)=>{
        d.strokeStyle=paint(d,color,-mh/2,mh,p.edgeAcross?mw:0)
        d.lineWidth=width*200
        for(const g of glyphs) draw(g,'strokeText',y0)
      }
      if(p.copyShadow) {
        const [dx,dy,color,alpha]=p.copyShadow
        d.save()
        d.translate(dx/sx,dy/sy)
        d.globalAlpha=parseInt(alpha,16)/255
        stroke(color,bleed,0)
        d.fillStyle='#'+color
        for(const g of glyphs) draw(g,'fillText',0)
        d.restore()
      }
      if(shade) stroke(shade,bleed,4)
      if(p.rim) stroke(p.rim[0],bleed,0)
      if(outline) stroke(outline,p.thick??thickness,0)
      if(outline||p.rim) d.shadowBlur=0
      if(p.glassEdge) {
        // 白色反光位于渐变笔画与深色轮廓之间，保留汉字内部的留白。
        stroke('ffffffed/fff4fc9e/ffffff40',.014,0)
      }
      const colors=[]
      for(const [key,color] of Object.entries(p.marks||{})) {
        let at=s.indexOf(key)
        while(at>=0) {
          for(let j=at;j<at+key.length;j++) colors[j]=color
          at=s.indexOf(key,at+key.length)
        }
      }
      if(p.highlight) {
        d.fillStyle='#'+p.highlight
        for(let j=0;j<glyphs.length;j++) if(colors[j]) {
          const [,u,width]=glyphs[j]
          d.fillRect(u-min-4,-mh/2-7,width+10,mh+14)
        }
      }
      for(let j=0;j<glyphs.length;j++) {
        d.fillStyle=paint(d,colors[j]||p.fill||ink,-mh/2,mh)
        if(p.keyStroke && colors[j]) {
          d.strokeStyle='#'+p.keyStroke
          d.lineWidth=10
          draw(glyphs[j],'strokeText',0)
        }
        if(p.bold){d.strokeStyle=d.fillStyle;d.lineWidth=p.bold;draw(glyphs[j],'strokeText',0)}
        draw(glyphs[j],'fillText',0)
      }
      d.restore()
    }
    d.restore()
  }
}

// 教程的底纹按纹理坐标定位。只在原有文字轮廓覆盖的范围内延续条纹和图形。
function tutorial(d,l) {
  const {w,h,x,y,plate}=l
  d.save()
  d.translate(-x,-y)
  function circle(cx,cy,r,color) {
    d.fillStyle='#'+color
    d.beginPath()
    d.arc(cx,cy,r,0,2*Math.PI)
    d.fill()
  }
  if(plate==='postIt'){
    d.translate(x,y)
    const g=d.createLinearGradient(0,0,-14.8,41.1)
    for(const [v,c] of [[0,'#bb9c3e'],[.22,'#bda040'],[.39,'#b89a32'],[.53,'#a3892a'],[.68,'#634e0e'],[.86,'#130b01'],[1,'#030200']]) g.addColorStop(v,c)
    d.fillStyle=g;d.fillRect(0,0,w,h)
  } else if(plate==='flecks'){
    let seed=226
    function rand(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
    for(let j=0;j<768;j++){
      const u=rand()*w,v=rand()*h
      d.fillStyle=rand()>.35?'#ffdedc9e':'#ac1f3332'
      d.fillRect(x+u,y+v,rand()*1.5,rand()*2.2)
    }
  } else if(plate==='navBeam'){
    d.translate(x,y)
    const n=h-(y===802||y===924?1:0)
    d.translate(w/2,n)
    d.scale(1,.164)
    const glow=d.createRadialGradient(0,0,2,0,0,42)
    for(const [v,c] of [[0,'#76dbff'],[.32,'#4196fecc'],[.63,'#1b4cc89a'],[1,'#182bc000']])glow.addColorStop(v,c)
    d.fillStyle=glow
    d.fillRect(-42,-43,84,60)
  } else if(plate==='skillArc'){
    d.translate(x,y)
    d.beginPath()
    d.moveTo(0,-1);d.quadraticCurveTo(12,-1,19,3)
    d.lineTo(19,14);d.quadraticCurveTo(8,10,0,11)
    d.closePath();d.fillStyle='#48b2ee'
    d.lineWidth=2.8;d.strokeStyle='#123654';d.stroke();d.fill()
  } else if(plate==='readyGlow'){
    const g=d.createRadialGradient(x+13,y+10,3,x+13,y+10,17)
    g.addColorStop(0,'#b53303');g.addColorStop(.52,'#431306')
    g.addColorStop(1,'#000000')
    d.fillStyle=g;d.fillRect(x,y,w,h)
  } else if(plate==='newLabel'){
    d.translate(x,y)
    d.beginPath()
    d.fillStyle='#ffffff'
    d.fillRect(0,0,w,h)
    d.strokeStyle='#ebebed'
    d.lineWidth=.8
    for(let v=27;v<=34;v+=1.45) {
      d.beginPath();d.moveTo(0,v);d.lineTo(32,v);d.stroke()
    }
  } else if (plate==='xmas') {
    const top=l.text.startsWith('每日')
    const g=d.createLinearGradient(0,y,0,y+h)
    g.addColorStop(0,top?'#9a090900':'#bb160538')
    g.addColorStop(.4,top?'#fffecf':'#ffd7628a')
    g.addColorStop(.77,top?'#fffcd3':'#ff791452')
    g.addColorStop(1,'#db34120a')
    d.fillStyle=g
    d.fillRect(x,y,w,h)
    d.fillStyle='#ffcf6d28'
    for(let j=0;j<w;j+=9)d.fillRect(j+x,y,.5,h)
  } else if (plate==='comet'){
    const grad=d.createLinearGradient(0,75,0,120)
    grad.addColorStop(0,'#0e0c12');grad.addColorStop(.65,'#120b0f');grad.addColorStop(1,'#842235')
    d.fillStyle=grad;d.fillRect(x,y,w,h)
    d.fillStyle='#eac6d430'
    for(let v=70;v<117;v+=3)d.fillRect(x,v,w,.95)
    d.fillStyle='#ffcce1';d.fillRect(x,108,w,2)
    d.fillStyle='#ffffff';d.fillRect(x,113,Math.max(0,503-x),6)
    for(const [r,edge,c] of [[25,5,'6a2d13'],[25,3,'df812d'],[25,1.6,'ffefaa']]){
      d.strokeStyle='#'+c;d.lineWidth=edge
      d.beginPath();d.arc(489,80,r,.5,3.5);d.stroke()
    }
  } else if (plate==='plume') {
    const dark=w===52
    d.fillStyle=dark?'#380f1c':'#72122a'
    d.fillRect(x,y+.8*h,w,h*.2)
    d.fillStyle=dark?'#654842':'#ffffff'
    d.fillRect(x,y+.85*h,w,h*.12)
    d.strokeStyle=dark?'#6f5119':'#ffc650'
    d.lineWidth=h*.124
    d.beginPath()
    d.arc(x+.5*w,y+.25*h,w*.49,-Math.PI,.98)
    d.stroke()
    d.lineWidth=h*.046
    d.strokeStyle=dark?'#776546':'#ffffe8'
    d.stroke()
  } else if (plate==='ticketTop') {
    const g=d.createLinearGradient(0,46,0,92)
    for(const [at,c] of [[0,'17132e'],[.53,'19162e'],[.88,'181a34'],[1,'28284b']])g.addColorStop(at,'#'+c)
    d.fillStyle=g
    d.fillRect(x,y,w,h)
    const bar=d.createLinearGradient(36,0,534,0)
    bar.addColorStop(0,'#ff8200')
    bar.addColorStop(1,'#ffcf00')
    d.fillStyle=bar
    d.fillRect(36,92,497,11)
    d.fillStyle='#366e9d40'
    for(let v=47;v<103;v+=3)d.fillRect(x,v,w,.84)
  } else if (plate==='ticketFoot') {
    // 斜放的兑换券在深色说明文字背后。沿券边恢复蓝条和可见的图案下缘。
    d.fillStyle='#202022'
    d.fillRect(x,y,w,h)
    // 延续说明条下层的暗灰色和网点，只接回被挡住的票边。
    for(let v=851;v<=881;v++)for(let u=46;u<=521;u++){
      const a=u-x,b=v-y,t=53+((a*157+b*29+a*b*3)&7)-3
      d.fillStyle='rgb('+t+','+t+','+t+')'
      d.fillRect(u,v,1,1)
    }
    d.fillStyle='#373737';d.fillRect(240,847,32,4);d.fillRect(74,849,3,2)
    d.translate(414,850)
    d.rotate(.073)
    d.fillStyle='#f6faff'
    d.save()
    d.rotate(-.073);d.translate(-414,-850)
    d.beginPath();d.rect(x,y,240-x,h);d.rect(272,y,x+w-272,h);d.clip()
    d.translate(414,850);d.rotate(.073)
    d.fillRect(-380,-18,506,28)
    d.fillStyle='#008eb8'
    d.fillRect(-380,-9,504,17)
    d.fillStyle='#1a7592'
    d.fillRect(-380,4,504,3)
    d.restore()
    d.fillStyle='#183e68'
    d.fillRect(72,-11,52,18)
    d.rotate(-.073)
    d.translate(-414,-850)
    d.beginPath()
    d.moveTo(492,837)
    d.lineTo(526,845)
    d.bezierCurveTo(534,854,518,868,508,862)
    d.lineTo(504,856)
    d.closePath()
    const edge=d.createLinearGradient(501,855,526,841)
    edge.addColorStop(0,'#532957')
    edge.addColorStop(.17,'#c26e99')
    edge.addColorStop(.36,'#eea0c1')
    edge.addColorStop(.5,'#db7eb6')
    edge.addColorStop(.67,'#ed98b9')
    edge.addColorStop(.75,'#86507d')
    edge.addColorStop(.9,'#db83b9')
    edge.addColorStop(1,'#e98bb2')
    d.fillStyle=edge
    d.fill()
    d.strokeStyle='#64415f'
    d.lineWidth=1.4
    d.stroke()
    d.fillStyle='#ffffff0a'
    for(let j=y;j<y+h;j+=2) for(let i=x+j%3;i<x+w;i+=3)d.fillRect(i,j,1,1)
  } else if (plate==='windowLight') {
    const bg=d.createLinearGradient(0,72,0,218)
    for(const [a,c] of [[0,'8cb4c8'],[.27,'bfdce8'],[.44,'a7bfce'],[.63,'738697'],[1,'4d6884']])bg.addColorStop(a,'#'+c)
    d.fillStyle=bg
    d.fillRect(x,y,w,h)
    function area(cx,cy,rr,color){
      const gradient=d.createRadialGradient(cx,cy,0,cx,cy,rr)
      gradient.addColorStop(0,'#'+color);gradient.addColorStop(1,'#'+color.substring(0,6)+'00')
      d.fillStyle=gradient;d.fillRect(x,y,w,h)
    }
    area(32,87,113,'d5f7fc')
    area(242,78,73,'447194ef')
    area(204,138,120,'d1e0ee')
    area(302,129,83,'ebf4ff')
    area(302,143,53,'d6e6ef')
    area(115,207,65,'3c5376')
    area(241,208,114,'8c9093')
    d.fillStyle='#254f8e3f'
    for(let v=161;v<220;v+=10)for(let u=20;u<153;u+=10){
      d.globalAlpha=Math.min(.8,Math.max(0,(153-u)/60))
      circle(u,v,3.5,'315b8e44')
    }
    d.globalAlpha=1
    if(y<100){
      d.save()
      d.beginPath();d.rect(x,y,77,h);d.rect(91,y,w-77,h-1);d.clip()
      const base=d.getImageData(0,0,w,h)
      const fade=d.createLinearGradient(0,93,0,151)
      fade.addColorStop(0,'#54658025');fade.addColorStop(1,'#3b5c8ad8')
      d.fillStyle=fade;d.fillRect(x,y,w,h)
      area(286,108,103,'d1e5faff')
      area(178,149,135,'a6c1d7')
      area(37,129,66,'60819fad')
      for(let v=111;v<=150;v+=10)for(let u=20;u<178;u+=10){
        d.globalAlpha=Math.min(.77,Math.max(0,(v-108)/37))*Math.min(1,(180-u)/60)
        circle(u,v,3.7,'28508484')
      }
      d.globalAlpha=1
      d.globalCompositeOperation='destination-in'
      const feather=d.createLinearGradient(x,0,x+270,0)
      for(const [v,c]of [[0,.055],[.07,.6],[.16,.94],[.46,.99],[.79,.96],[.925,.74],[1,.22]])feather.addColorStop(v,'rgba(0,0,0,'+c+')')
      d.fillStyle=feather;d.fillRect(x,y,w,h)
      const bottom=d.createLinearGradient(0,72,0,149)
      for(const [v,c]of [[0,.09],[.16,.88],[.6,1],[.83,.98],[1,.97]])bottom.addColorStop(v,'rgba(0,0,0,'+c+')')
      d.fillStyle=bottom;d.fillRect(x,y,w,h)
      d.restore()
      // 下面另有一层字。只在这一行里淡回两行共用的底色。
      const pixels=d.getImageData(0,0,w,h),data=pixels.data
      for(let v=0;v<h;v++)for(let u=0;u<w;u++){
        const ratio=Math.min(1,Math.max(0,(v-54)/22))*Math.min(1,Math.max(0,(u-42)/37))
        const fade=ratio*ratio*(3-2*ratio)
        for(let ch=0;ch<4;ch++){
          const k=4*(v*w+u)+ch
          data[k]=Math.round(base.data[k]*fade+data[k]*(1-fade))
          if(u<82 && v>=60){
            const f=Math.min(1,(v-59)/12)*Math.min(1,(82-u)/16)
            const tone=[92,126,152,255][ch]+(ch===3?0:((u*3+v*7)%11)-5)
            data[k]=Math.round(tone*f+data[k]*(1-f))
          }
        }
      }
      d.putImageData(pixels,0,0)
    }
    // 腕部、袖口与下行词尾的交界。
    d.fillStyle='#e4bba9'
    d.beginPath()
    d.moveTo(316,129);d.lineTo(350,132);d.quadraticCurveTo(353,136,342,159);d.quadraticCurveTo(321,160,316,129);d.closePath();d.fill()
    d.fillStyle='#c8416e'
    d.beginPath();d.moveTo(352,135);d.quadraticCurveTo(338,154,316,147);d.quadraticCurveTo(322,177,354,180);d.lineTo(345,169);d.lineTo(361,141);d.closePath();d.fill()
    d.fillStyle='#452b40'
    d.beginPath();d.moveTo(352,138);d.lineTo(348,133);d.quadraticCurveTo(351,146,316,144);d.lineTo(317,150);d.quadraticCurveTo(336,153,345,145);d.lineTo(342,155);d.quadraticCurveTo(349,147,352,138);d.fill()
    d.fillStyle='#c8416e';d.beginPath();d.moveTo(342,155);d.lineTo(350,146);d.lineTo(348,163);d.lineTo(340,168);d.fill()
  } else if (plate==='goldInvitation'){
    const g=d.createRadialGradient(277,133,55,277,133,164)
    for(const [a,c]of [[0,'a2964c'],[.36,'958a44'],[.72,'887e3c'],[1,'726830']])g.addColorStop(a,'#'+c)
    d.fillStyle=g
    d.fillRect(x,y,w,h)
    for(let v=y;v<y+h;v+=2) for(let u=x;u<x+w;u+=2){
      d.fillStyle=((u*1237^v*763)%11>5)?'#debe5115':'#413a3212'
      d.fillRect(u,v,1,1)
    }
  } else if (plate==='honeycomb') {
    const bands=d.createLinearGradient(0,76,0,219)
    for(const [at,col] of [[0,'192837'],[.19,'5f829d'],[.42,'638ea8'],[.53,'354960'],[.91,'254770'],[1,'19304b']]) bands.addColorStop(at,'#'+col)
    d.fillStyle=bands
    d.fillRect(x,y,w,h)
    d.strokeStyle='#accade28'
    d.lineWidth=1
    for(let j=-1;j<=11;j++)
      for(let i=-1;i<=21;i++){
        d.beginPath()
        for(let a=0;a<=6;a++) d.lineTo(18*i+12*Math.cos(a*Math.PI/3),j*20.8+10.4*(i&1)+12*Math.sin(a*Math.PI/3)+82)
        d.stroke()
      }
    const light=d.createRadialGradient(223,115,8,218,113,108)
    light.addColorStop(0,'#deeafad8')
    light.addColorStop(1,'#ebf3fb00')
    d.fillStyle=light
    d.fillRect(x,y,w,h)
  } else if (plate==='night'){
    const grad=d.createLinearGradient(12,32,68,118)
    grad.addColorStop(0,'#071328')
    grad.addColorStop(.5,'#111c2a')
    grad.addColorStop(1,'#2e3445')
    d.fillStyle=grad;d.fillRect(x,y,w,h)
    d.fillStyle='#07314b50'
    for(let i=x;i<x+w;i+=3) d.fillRect(i,y,1,h)
    d.fillStyle='#d5d5ff28'
    for(let i=x;i<x+w;i+=4)for(let v=y;v<y+h;v+=4)d.fillRect(i+v%3,v,.7,1)
  } else if (plate==='training'){
    // AEGIS 下方的蓝色光环随环心延续，不在四个单字边界断开。
    const halo=d.createRadialGradient(181,92,3,181,92,110)
    for(const [p,c]of [[0,'051a85'],[.35,'0b5aee'],[.48,'3fb2ef'],[.52,'1345e2'],[.66,'2232ba'],[.79,'0f57e6'],[.84,'4dc1fe'],[.9,'032699'],[1,'084fc2']])halo.addColorStop(p,'#'+c)
    d.fillStyle=halo;d.fillRect(x,y,w,h)
    d.fillStyle='#72daff6a'
    for(let v=62;v<120;v+=4)d.fillRect(x,v,w,.6)
  } else if (plate==='snow'){
    const snow=d.createLinearGradient(7,y,269,y)
    for(const [p,c]of [[0,'273247'],[.29,'3d4057'],[.52,'2d2945'],[.73,'3b4465'],[1,'293756']])snow.addColorStop(p,'#'+c)
    d.fillStyle=snow;d.fillRect(x,y,w,h)
    for(let i=0;i<w;i++){
      const u=(i*97+13)%w
      const v=(i*133+79)%h
      d.fillStyle=i%4?'#d0ddff54':'#8383aaaa'
      d.fillRect(u+x,v+y,i%7?.7:2,.86)
    }
    d.fillStyle='#ddddff33'
    for(let v=12;v<122;v+=6)d.fillRect(x,v,w,1.3)
    // 延续新手徽章被日文字遮挡的左折角，外沿与原有三道轮廓相接。
    if(y<45) {
      for(const [edge,t] of [['#0b1849',12],['#ffffff',9],['#316888',5.6],['#11121a',3.6]]) {
        d.beginPath();d.moveTo(268,25);d.lineTo(258,61);d.lineTo(277,81)
        d.lineCap='round';d.strokeStyle=edge;d.lineWidth=t;d.stroke()
      }
      d.fillStyle='#e6aa2a'
      d.beginPath();d.moveTo(270,28);d.lineTo(291,49);d.lineTo(282,81);d.lineTo(260,60);d.fill()
    }
  } else if (plate==='park') {
    // 字牌内的栅栏由上下栏杆斜率确定，两种尺寸的透视各自独立。
    const small=x>50
    if(x===99) {
      const sky=d.createLinearGradient(111,50,400,79)
      for(const [t,c] of [[0,'faf9fa'],[.2,'d6f5fc'],[.4,'4d957a'],[.65,'357879'],[.8,'62783e'],[1,'848e80']])sky.addColorStop(t,'#'+c)
      d.fillStyle=sky;d.fillRect(x,y,w,h)
      d.fillStyle='#bfbfc7';d.fillRect(372,58,70,14)
      d.fillStyle='#233e18';d.fillRect(174,84,271,30)
      const palette=['e5d62c','225c37','389e57','de4911','6f7e32']
      for(let i=0;i<400;i++){
        const u=(i*71)%279+165,v=(i*53)%21+82
        d.fillStyle='#'+palette[Math.floor(i/3)%5]
        d.fillRect(u,v,3,2)
      }
    }
    const centers=small?[110,132,154,175,195,213,230,247,261,274,289,303,315,326,336,345,355,364]:
       [26,53,79,105,129,151,171,190,209,227,244,260,274,289,303,316,328,341,351]
    for (const u of centers) {
      d.beginPath()
      d.moveTo(u-1.2,y+7)
      d.lineTo(u+1.4,y+h-6)
      d.strokeStyle=u>285?'#2b596581':'#00c7ae91'
      d.lineWidth=2
      d.stroke()
    }
  } else if (plate==='orange' && h<30) {
    d.fillStyle='#eb6811'
    d.fillRect(x,30,w,10)
  } else if (plate==='galaxy') {
    d.translate(x,y)
    d.fillStyle='#11374a92'
    d.fillRect(0,0,w,h)
    for(let v=0;v<h;v+=3) {
      d.fillStyle='#10243977'
      d.fillRect(0,v,w,1.5)
      d.fillStyle='#67748c42'
      d.fillRect(0,v+1.5,w,1)
    }
    for(let u=0;u<w;u+=5) {
      d.fillStyle='#a3bdd71c'
      d.fillRect(u,0,1,h)
    }
    d.translate(-x,-y)
  } else if (plate==='books'){
    const bg=d.createLinearGradient(0,y,0,y+h)
    for(const [v,c]of [[0,'8f939e'],[.5,'7e818a'],[1,'75777e']]) bg.addColorStop(v,'#'+c)
    d.fillStyle=bg;d.fillRect(x,y,w,h)
    for(const [u,b,c]of [[7,59,'44446269'],[66,18,'39304737'],[92,128,'50536072'],[111,15,'42759a69'],[206,33,'714d5d46'],[295,24,'59577e75']]){
      d.fillStyle='#'+c;d.fillRect(u,22,b,92)
    }
  } else if (plate==='warmPick'){
    const bg=d.createLinearGradient(133,y,418,y)
    for(const [k,color] of [[0,'cf7541'],[.08,'a35028'],[.35,'432215'],[.51,'150b17'],[.81,'844019'],[1,'ac5012']])bg.addColorStop(k,'#'+color)
    d.fillStyle=bg
    d.fillRect(x,y,w,h)
    for(let u=x;u<x+w;u+=3){
      d.fillStyle='#ffe88633'
      for(let v=y;v<y+h;v+=3)d.fillRect(u,v,1,1)
    }
  } else if (plate==='questBlue') {
    // 协力标题底的两根竖梁与渐变。沿画面的位置计算，避免在字框边缘重启纹理。
    const band=d.createLinearGradient(0,73,0,173)
    for(const [t,c] of [[0,'1189cf'],[.35,'178ad4'],[.59,'218fda'],[.76,'429fdf'],[.9,'6db4e6'],[1,'88beea']])band.addColorStop(t,'#'+c)
    d.fillStyle=band
    d.fillRect(x,y,w,h)
    for(const u of [55,378]){
      const shade=d.createLinearGradient(u-29,0,u+29,0)
      for(const [t,c] of [[0,'00234d00'],[.4,'00264b74'],[.51,'001943bd'],[.66,'00244975'],[1,'0d386100']])shade.addColorStop(t,'#'+c)
      d.fillStyle=shade
      d.fillRect(u-29,y,58,h)
    }
    d.fillStyle='#b4ecff2b'
    for(let v=y;v<y+h;v+=4)for(let u=x;u<x+w;u+=4)d.fillRect(u,v,1.3,1.3)
  } else if (plate==='referral'){
    const grad=d.createRadialGradient(282,134,4,282,134,181)
    for(const [p,c] of [[0,'#a99b4f'],[.55,'#978c42'],[1,'#7f7535']])grad.addColorStop(p,c)
    d.fillStyle=grad;d.fillRect(x,y,w,h)
    d.fillStyle='#f6bf5324'
    for(let i=0;i<40;i++) {
      const a=i*Math.PI/20
      d.beginPath()
      d.moveTo(282,133)
      for(let j=0;j<2;j++)d.lineTo(282+190*Math.cos(a+j*.075),133+190*Math.sin(a+j*.075))
      d.fill()
    }
    d.fillStyle='#b9265d48'
    for(let v=y;v<y+h;v+=3)for(let u=x;u<x+w;u+=3)d.fillRect(u,v,1.4,1.2)
  } else if (plate==='ashPin'){
    d.fillStyle='#242323'
    d.fillRect(x,y,w,h)
    d.fillStyle='#65575686'
    for(let v=14;v<y+h;v+=3)d.fillRect(x,v,w,1)
    const hair=d.createLinearGradient(125,35,150,26)
    for(const [p,c]of [[0,'#ecbfc6'],[.18,'#facedd'],[.25,'#cc95a9'],[.32,'#ffdaea'],[.67,'#f8cad8'],[.87,'#ffe3ef'],[1,'#c9879c']])hair.addColorStop(p,c)
    d.fillStyle=hair
    d.beginPath();d.moveTo(144,9);d.quadraticCurveTo(150,29,154,60);d.lineTo(126,60);d.lineTo(126,9);d.fill()
    d.strokeStyle='#9e7286';d.lineWidth=1.5;d.stroke()
    d.strokeStyle='#d897a9';d.lineWidth=1.1;d.beginPath();d.moveTo(131,16);d.quadraticCurveTo(137,44,145,56);d.stroke()
    d.strokeStyle='#ffc5d9';d.lineWidth=1;d.beginPath();d.moveTo(134,15);d.quadraticCurveTo(139,40,149,57);d.stroke()
  } else if (plate==='newsprintEdge'){
    // 标题向两侧缩进，灰蓝插画和红底网纹从字框边缘接到各自的轮廓。
    for(let v=y;v<y+h;v++)for(let u=x;u<x+w;u++){
      const left=u<260,m=left?u-x:x+w-u
      if(m>(left?21:20))continue
      const p=(v-y),c=(u*3+v*5)%4
      d.globalAlpha=Math.min(1,(22-m)/4)
      d.fillStyle=['#ce2063','#df2d6e','#dc2268'][(u+2*v)%3]
      const boundary=10+(m-3)*.48+.031*(m-3)**2
      if(left&&p>=boundary){
        const e=p-boundary
        d.fillStyle=e<2?'#53245c':e<4?'#ebdaff':['#aeafe6','#9caade','#c5b6dd','#8c9acf'][c]
      }else if(!left&&m<21+p*.16){
        const curl=m-(13+Math.sin((p-9)/8)*1.8+p*.092)
        d.fillStyle=curl>4?'#182253':curl>2?'#2b4282':['#41598d','#6175b1','#53659c','#5974ac'][(c+Math.floor((u+v*1.2)/3))%4]
        d.globalAlpha*=Math.min(1,m/9,(21-m)/5)
      }
      d.fillRect(u,v,1,1)
    }
    d.globalAlpha=1
  } else if (plate==='sunFlare'){
    const g=d.createRadialGradient(429,53,7,429,53,57)
    for(const [a,b]of [[0,'#fedfc5'],[.25,'#ec7626'],[.46,'#ed6919'],[.53,'#de6116'],[.78,'#ed6918']])g.addColorStop(a,b)
    d.fillStyle=g;d.fillRect(x,y,w,h)
    d.fillStyle='#c34d19'
    d.beginPath();d.moveTo(387,57);d.quadraticCurveTo(400,68,403,86)
    d.lineTo(411,81);d.lineTo(405,60);d.fill()
  } else if (plate==='shoulder'){
    const colors=d.createLinearGradient(408,92,450,95)
    for(const [a,c]of [[0,'#423839'],[.06,'#e6b68c'],[.18,'#efbc98'],[.85,'#e79266']])colors.addColorStop(a,c)
    d.fillStyle='#ec6817';d.fillRect(x,y,w,h)
    d.fillStyle='#252124';d.fillRect(x,102,w,26)
    d.beginPath();d.moveTo(407,130);d.quadraticCurveTo(403,75,444,94)
    d.quadraticCurveTo(494,69,516,127);d.closePath();d.fillStyle=colors;d.fill()
    d.beginPath();d.moveTo(427,84);d.lineTo(461,103);d.lineTo(488,90)
    d.lineTo(515,129);d.lineTo(453,129);d.closePath();d.fillStyle='#263755';d.fill()
    d.strokeStyle='#1b2230';d.lineWidth=1.3;d.stroke()
    d.beginPath();d.moveTo(429,90);d.lineTo(450,105);d.lineTo(478,130)
    d.lineTo(458,128);d.closePath();d.fillStyle='#834473';d.fill()
  } else if (plate==='gemClear'){
    const glow=d.createRadialGradient(257,153,6,257,153,240)
    for(const [a,b] of [[0,'#ffffec'],[.3,'#e4f7f8'],[.6,'#76c3f1'],[.88,'#3380b7'],[1,'#417fac']])glow.addColorStop(a,b)
    d.fillStyle=glow;d.fillRect(x,y,w,h)
    const cyan=d.createLinearGradient(0,y,0,y+h)
    cyan.addColorStop(0,'#25d8ed77');cyan.addColorStop(.54,'#92d2fa05');cyan.addColorStop(1,'#cbaaba25')
    d.fillStyle=cyan;d.fillRect(x,y,w,h)
    for(let u=x;u<x+w;u+=3)for(let v=y;v<y+h;v+=3){
      d.fillStyle=(u*37^v*229)%11<4?'#ffeef335':'#4838732c'
      d.fillRect(u,v,2.4,2.2)
    }
    d.fillStyle='#efffff60'
    for(const [cx,cy,r] of [[381,110,8],[524,165,9],[42,146,4]]){
      d.beginPath()
      for(let a=0;a<8;a++){
        const t=a*Math.PI/4,rr=a%2?.27*r:r
        d.lineTo(cx+rr*Math.cos(t),cy+rr*Math.sin(t))
      }
      d.fill()
    }
  } else if (plate==='river'){
    const t=d.createLinearGradient(0,76,0,125)
    for(const [u,c] of [[0,'bbddff'],[.25,'cceeff'],[.4,'ddeeff'],[.56,'bbcedd'],[.67,'8b9ca5'],[.82,'7d8c87'],[.94,'bbccbb'],[1,'829885']]) t.addColorStop(u,'#'+c)
    d.fillStyle=t;d.fillRect(x,y,w,h)
    for(let v=75;v<127;v+=3){
      d.fillStyle='#ffffff2f';d.fillRect(0,v,240,1.4)
      for(let i=x;i<240;i+=3){
        d.fillStyle=(v*641^i*97)%13>3?'#3755751a':'#faf9ee3f'
        d.fillRect(i,v,1,1)
      }
    }
    d.beginPath();d.moveTo(224,63);d.lineTo(265,63);d.lineTo(265,126);d.lineTo(212,126);d.closePath()
    d.save();d.clip();d.fillStyle='#c6c5cc';d.fillRect(x,y,w,h)
    for(let i=82;i<125;i+=14){
      d.fillStyle='#fffeff';d.beginPath();d.moveTo(219,i);d.lineTo(272,i+14);d.lineTo(272,i+21);d.lineTo(217,i+7);d.fill()
    }
    d.restore()
    d.fillStyle='#fafafa';d.beginPath();d.moveTo(226,52);d.lineTo(240,52);d.lineTo(224,125);d.lineTo(210,125);d.fill()
  } else if (plate==='supporters'){
    d.fillStyle='#0c1134';d.fillRect(x,y,w,h)
    d.beginPath();d.moveTo(-2,25);d.lineTo(22,21);d.lineTo(45,21);d.lineTo(53,18)
    d.lineTo(64,20);d.lineTo(83,18);d.lineTo(87,20);d.lineTo(107,17);d.lineTo(117,21)
    d.lineTo(110,34);d.lineTo(93,36);d.lineTo(51,40);d.lineTo(14,44);d.lineTo(-2,50)
    d.closePath();d.strokeStyle='#fbffff';d.lineJoin='round';d.lineWidth=4;d.stroke()
    for(const [cx,cy,r]of [[114,16,11.5],[68,15,3.4],[76,14,4.2]]){
      d.beginPath()
      for(let i=0;i<10;i++){
        const a=i*Math.PI/5-1.59,t=i%2?r*.47:r
        d.lineTo(cx+Math.cos(a)*t,cy+Math.sin(a)*t)
      }
      d.closePath()
      d.strokeStyle='#0c1134';d.lineWidth=r>5?8:4;d.stroke()
      d.strokeStyle='#ffffff';d.lineWidth=r>5?4.7:2.7;d.stroke()
      d.fillStyle='#ffcf02';d.fill()
    }
  } else if (plate==='plastic') {
    // 同一部徽在三种底图上，黑橙分界、丝带和投影各有独立的纹理坐标。
    let cx=0,cy=0,r=0
    if(x===83) {
      d.fillStyle='#0b0b0d';d.fillRect(x,y,w,h)
      d.fillStyle='#48454b44'
      for(let u=86;u<284;u+=3)for(let v=65;v<101;v+=3)d.fillRect(u,v,.8,1)
      d.fillStyle='#0f0f10';d.fillRect(x,97,w,.85)
      d.fillStyle='#e65b02';d.fillRect(x,101,w,60)
      d.fillStyle='#fdc16635'
      for(let v=101;v<y+h;v+=3)for(let u=x+v%2;u<x+w;u+=3)d.fillRect(u,v,.9,1.5)
      cx=96;cy=106;r=12
    } else {
      d.fillStyle='#fcfcff';d.fillRect(x,y,w,h)
      d.fillStyle='#97a2de48'
      for(let i=4;i<460;i+=16)d.fillRect(i,y,.75,h)
      for(let i=6;i<156;i+=16)d.fillRect(x,i,w,.6)
      if(x===52){
        // 仅保留字左侧原有的丝带。
        cx=174;cy=44;r=9
      }else if(x===253){
        // 此处标志右侧已是白色方格。
        d.fillStyle='#495bdf';d.fillRect(x,120,w,7)
        cx=261;cy=88;r=17
      }
    }
    if(r){
      function tile(u,v,s){
        for(const [dy,col] of [[2,'#363335'],[0,'#cdccce']]){
          d.fillStyle=col
          d.beginPath()
          d.moveTo(u-s,v+dy)
          d.lineTo(u,v+dy-s)
          d.lineTo(u+s,v+dy)
          d.lineTo(u,v+dy+s)
          d.closePath()
          d.fill()
        }
      }
      if(x===253) {cx=261;cy=89;r=16}
      tile(cx,cy,r)
      if(x===52) tile(cx-7,cy-7,6)
      if(x===83) tile(173,64,11)
      if(x===253) tile(364,53,11)
    }
  } else if (plate==='carat') {
    const colors={'401':['99eeff','66d1ff','4aafe3'],'635':['333333','333333','333333'],'922':['ec8dae','f69cae','ffb6aa'],'918':['eacc87','f6d98e','ffe492'],wall:['274047','34515a','3a5070']}[l.grid]
    const grad=d.createLinearGradient(0,y,0,y+h)
    colors.forEach((c,i)=>grad.addColorStop(i*.5,'#'+c))
    d.fillStyle=grad
    d.fillRect(x,y,w,h)
    if(l.grid==='wall') {
      d.fillStyle='#77cbd732'
      for(let i=y;i<y+h;i+=3) d.fillRect(x,i,w,1)
      d.fillStyle='#132a4666'
      for(let i=18;i<x+w;i+=16)d.fillRect(i,y,1,h)
    } else {
      d.fillStyle='#17223221'
      for(let i=27;i<x+w;i+=65)d.fillRect(i,y,1,h)
      d.fillRect(x,75,w,1)
      d.transform(1,0,1,1,0,0)
      for(let i=-80;i<x+w;i+=65)d.fillRect(i,y,.7,h)
    }
  } else if (plate==='collar') {
    function patch(color,points) {
      d.fillStyle='#'+color
      d.beginPath()
      for(const a of points)d.lineTo(...a)
      d.closePath()
      d.fill()
    }
    if(x>350) {
      d.fillStyle='#ed6715'; d.fillRect(x,y,w,h)
      patch('19181b',[[395,102],[542,102],[542,129],[395,129]])
      patch('efb48d',[[413,90],[426,86],[470,86],[491,99],[515,128],[412,129]])
      patch('df835e',[[414,89],[432,86],[451,99],[449,104],[422,97],[416,128]])
      patch('223155',[[442,86],[448,87],[489,109],[516,128],[479,129]])
      patch('613d67',[[448,89],[460,100],[490,121],[501,126],[478,125]])
    } else {
      d.fillStyle='#9fb6e9';d.fillRect(x,y,w,h)
      patch('f2b582',[[66,101],[120,101],[129,126],[62,126]])
      patch('191820',[[8,102],[39,102],[20,127],[7,127]])
    }
  } else if (plate==='carnival') {
    // 片名和小字下的玫红色印刷网纹，保留人物的黑白边缘。
    d.fillStyle='#da2468'
    d.fillRect(x,y,w,h)
    d.fillStyle='#e896ac78'
    for(let v=0;v<h;v+=3)for(let u=v%2;u<w;u+=3)d.fillRect(u+x,y+v,1,1.5)
    d.fillStyle='#38286156'
    for(let v=2;v<h;v+=3)for(let u=v%2;u<w;u+=3)d.fillRect(u+x,y+v,1.5,1)
  } else if (plate==='matchGrid') {
    d.translate(x,y)
    d.fillStyle=gradStore()
    function gradStore(){
      const p=d.createLinearGradient(0,0,0,h)
      p.addColorStop(0,'#0a7bbd')
      p.addColorStop(.24,'#0789df')
      p.addColorStop(.55,'#259cee')
      p.addColorStop(.85,'#6bbdf0')
      p.addColorStop(1,'#a9dbf4')
      return p
    }
    d.fillRect(0,0,w,h)
    d.fillStyle='#2658aa33'
    for(let u=-6;u<w;u+=22)d.fillRect(u,0,1,h)
    for(let v=0;v<h;v+=10)d.fillRect(0,v,w,.7)
    d.fillStyle='#1459956d'
    d.fillRect(1,h*.49,w,3)
  } else if (plate==='commission') {
    d.fillStyle='#'+l.baseColor
    d.fillRect(x,y,w,h)
    d.fillStyle='#444046'
    d.fillRect(20,2,111,16)
    d.fillStyle='#c9752d'
    d.beginPath()
    d.moveTo(9,4)
    d.lineTo(22,4)
    d.lineTo(11,34)
    d.fill()
  } else if (plate==='station') {
    const blue=l.text==='东京'
    // 每格 128 像素，两半各画同一条弧线，接点与相邻半格共用坐标。
    d.translate(x-(blue?4:60),y)
    d.lineWidth=2.85
    d.strokeStyle='#0566a5'
    d.beginPath()
    d.moveTo(13,17)
    d.bezierCurveTo(22,1,64,2,65,19)
    d.quadraticCurveTo(65,24,60,25)
    d.stroke()
    d.strokeStyle='#e62e89'
    d.beginPath()
    d.moveTo(37,23)
    d.bezierCurveTo(41,45,97,48,106,24)
    d.stroke()
  } else if (plate==='chalkStars') {
    d.translate(x,y)
    d.transform(1,0,-.21,1,0,0)
    d.fillStyle='#f46695'
    for (const [u,v,r] of [[106,34,19],[122,27,12],[341,35,17],[362,26,22]]) {
      d.beginPath()
      for(let k=0;k<8;k++) {
        const a=k*Math.PI/4,t=k%2?r*.23:r
        d.lineTo(u+Math.cos(a)*t*.76,v+Math.sin(a)*t)
      }
      d.closePath()
      d.fill()
    }
    d.fillRect(42,34,124,1.5)
    d.fillRect(291,25,135,1.5)
  } else if (plate==='outdoors') {
    d.fillStyle='#a4e92d'
    d.fillRect(14,105,107,12)
    for(const [i,c] of ['baff32','5d8217','000000','000000b5','00000082','00000079','0000006f','00000062','00000052','0000003e','0000002c','0000001c','00000010','00000007','00000002'].entries()){
      d.fillStyle='#'+c
      d.fillRect(14,117+i,107,1)
    }
    for(const [a,b,color] of [[35,110,'c2b88a'],[65,107,'1d3a21'],[99,108,'f2defa']]) {
      d.fillStyle='#'+color
      d.beginPath()
      d.moveTo(a-12,105)
      d.lineTo(a+13,105)
      d.lineTo(a,b)
      d.fill()
    }
  } else if (plate==='sky') {
    d.strokeStyle='#ffffff'
    d.lineWidth=2.65
    for(let tx=-1.42;tx<1000;tx+=21.02) {
      d.beginPath()
      d.moveTo(tx,0)
      d.lineTo(tx+300,300)
      d.stroke()
    }
    if (y>120) {
      for(const [off,col] of [[0,'ffffff'],[2.8,'424dbb'],[6.4,'ffffff'],[8.8,'464eb8'],[12,'c2bbd6'],[22,'302138'],[23,'8671ad']]) {
        d.fillStyle='#'+col
        d.beginPath()
        d.moveTo(518,260+off)
        d.bezierCurveTo(555,219+off,587,221+off,611,218+off)
        d.bezierCurveTo(625,217+off,632,214+off,651,209+off)
        d.lineTo(651,285)
        d.lineTo(518,285)
        d.fill()
      }
      d.beginPath()
      d.moveTo(556,258)
      d.quadraticCurveTo(579,224,618,235)
      d.lineTo(646,253)
      d.lineTo(649,262)
      d.fillStyle='#e8e6ec'
      d.fill()
      d.strokeStyle='#201720'
      d.lineWidth=1.4
      d.stroke()
      d.fillStyle='#ffdec8'
      d.beginPath()
      d.moveTo(586,233)
      d.lineTo(612,256)
      d.lineTo(620,259)
      d.lineTo(614,234)
      d.stroke()
      d.fill()
    }
  } else if (plate==='aquaStripe') {
    d.strokeStyle='#f9feff'
    d.lineWidth=3.66
    for(let q=-36;q<-12;q++) {
      d.beginPath()
      d.moveTo(21*q+1210-3.5,1210)
      d.lineTo(21*q+1268-3.5,1268)
      d.stroke()
    }
  } else if (plate==='choco') {
    d.strokeStyle='#efbfa836'
    d.lineWidth=1.25
    for(let a=x;a<x+w+h;a+=4) {
      d.beginPath()
      d.moveTo(a,y)
      d.lineTo(a-h,y+h)
      d.stroke()
    }
  } else if (plate==='node') {
    d.fillStyle='#251539'
    d.roundRect(37,239,56,22,5)
    d.fill()
    d.fillStyle='#7715ad'
    d.fillRect(39,251,52,7)
    for(const [r,col] of [[45,'36215b'],[43,'123383'],[41,'05abf1'],[38,'00eaff'],[36,'ffffff']])
      circle(66,305,r,col)
  } else if (plate==='place') {
    d.fillStyle='#ff7200'
    d.fillRect(70,140,450,20)
  } else if (plate==='lattice') {
    d.strokeStyle='#ffffff6a'
    d.lineWidth=.8
    for(let t=286;t<610;t+=22) {
      d.beginPath()
      d.moveTo(t,775)
      d.lineTo(t-12,849)
      d.moveTo(t-15,812)
      d.lineTo(t+35,784)
      d.moveTo(t-15,812)
      d.lineTo(t+35,840)
      d.stroke()
    }
  } else if (plate==='navy') {
    for(let i=y-y%3;i<y+h;i+=3) {
      d.fillStyle='#0274b732'
      d.fillRect(x,i,w,.8)
      d.fillStyle='#01001e45'
      for(let j=x-x%3+(i%6?.5:2);j<x+w;j+=3)d.fillRect(j,i,1,2)
    }
  } else if (plate==='enamel') {
    const g=d.createLinearGradient(36,0,534,0)
    g.addColorStop(0,'#ff8200')
    g.addColorStop(1,'#ffce00')
    d.fillStyle=g
    d.fillRect(36,92,497,11)
    d.fillStyle='#3364982a'
    for(let a=y;a<y+h;a+=3)d.fillRect(x,a,w,.64)
  } else if (plate==='stellar') {
    d.fillStyle='#13688928'
    for(let a=53;a<122;a+=26)d.fillRect(x,a,w,1)
    for(let b=126;b<450;b+=26)d.fillRect(b,y,1,h)
    const g=d.createLinearGradient(108,0,451,0)
    g.addColorStop(0,'#ff7e00')
    g.addColorStop(1,'#ffcc00')
    d.fillStyle=g
    d.fillRect(x,110,w,12)
    d.fillStyle='#80223126'
    for(let v=110;v<122;v+=3) for(let u=x;u<x+w;u+=3) d.fillRect(u+v%2,v,1,1)
    for(const [u,v,r] of [[451,79,27],[466,93,12]]) {
      const a=d.createRadialGradient(u,v,0,u,v,r)
      a.addColorStop(0,'#ffffef')
      a.addColorStop(.27,'#ff6317b0')
      a.addColorStop(1,'#f74a0000')
      d.fillStyle=a
      d.fillRect(x,y,w,h)
    }
  } else if (plate==='completeGlow') {
    const g=d.createLinearGradient(x,y,x+w,y-11)
    for(const [stop,color] of [[0,'100f13'],[.26,'301a16'],[.58,'794226'],[.83,'70544a'],[1,'211015']]) g.addColorStop(stop,'#'+color)
    d.fillStyle=g;d.fillRect(x,y,w,h)
    for (const v of [295.5,335.5]) {
      d.fillStyle='#eba947'
      d.fillRect(x,v,w,1.2)
    }
    for(const [u,v,r] of [[237,336,32],[312,296,22]]) {
      const light=d.createRadialGradient(u,v,1,u,v,r)
      light.addColorStop(0,'#fff5a9')
      light.addColorStop(.23,'#ff9913d3')
      light.addColorStop(1,'#ff530700')
      d.fillStyle=light;d.fillRect(x,y,w,h)
    }
    d.fillStyle='#ffffff12'
    for(let a=y;a<y+h;a+=2)for(let b=x+(a%3);b<x+w;b+=3)d.fillRect(b,a,1,1)
  } else if (plate==='progress') {
    const g=d.createRadialGradient(444,394,0,444,394,70)
    g.addColorStop(0,'#ffc14378')
    g.addColorStop(1,'#ffc14300')
    d.fillStyle=g
    d.fillRect(x,y,w,h)
  }
  d.restore()
}


function texture(d,l) {
  const {w,h,grain,tint}=l
  if(l.plate) tutorial(d,l)
  d.save()
  // 与原图相接的柔光底。水平方向仅末端衰减，避免切断相邻字的光晕。
  if(l.aura) {
    const [color,cx,cy,rx,ry,strength]=l.aura
    d.fillStyle='#'+color
    for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
      const u=Math.max(x+.5-cx,0)/rx, v=(y+.5-cy)/ry
      d.globalAlpha=strength*Math.exp(-u*u-v*v)
      d.fillRect(x,y,1,1)
    }
    d.globalAlpha=1
  }
  // 局部重接原图中被文字遮住的边线。坐标均相对于清字框。
  for(const [color,points] of l.underlines||[]) {
    d.fillStyle='#'+color
    d.beginPath()
    for(const [x,y] of points)d.lineTo(x,y)
    d.closePath()
    d.fill()
  }
  if(l.crest) {
    // “都会”竖题的窄带横跨海浪、衣襟和圆角，用同心弧延续被原字挡住的纹理。
    d.save()
    d.fillStyle='#0a6394'
    d.fillRect(0,0,w,h)
    d.lineWidth=1
    for(let y=6;y<78;y+=8) for(let x=(y%16)-16;x<52;x+=16) {
      d.fillStyle='#0a6394'
      d.strokeStyle='#053355'
      for(let a=10;a>=2;a-=2.65) {
        d.beginPath()
        d.arc(x,y,a,Math.PI,2*Math.PI)
        if(a===10)d.fill()
        d.stroke()
      }
    }
    d.strokeStyle='#141514'
    d.lineWidth=1.8
    d.fillStyle='#97b268'
    d.beginPath()
    d.moveTo(29,22);d.quadraticCurveTo(23,34,19,37)
    d.quadraticCurveTo(19,40,23,41);d.lineTo(30,48);d.lineTo(19,45);d.lineTo(26,62)
    d.lineTo(39,77);d.lineTo(42,20);d.fill();d.stroke()
    d.fillStyle='#714b79'
    d.strokeStyle='#261e2b'
    d.beginPath()
    d.moveTo(0,71);d.lineTo(19,46);d.lineTo(27,64);d.lineTo(31,76);d.lineTo(7,80)
    d.closePath();d.fill();d.stroke()
    d.strokeStyle='#b58eb4'
    d.lineWidth=1.1
    for(let r=7;r<27;r+=5) {
      d.beginPath();d.arc(7,52,r,.41,2.28);d.stroke()
    }
    d.strokeStyle='white'
    d.lineWidth=2
    d.beginPath();d.roundRect(.5,-1,77,77,12);d.stroke()
    d.restore()
  }
  if(l.ticket) {
    const k=l.ticket==='magic'
    const g=d.createLinearGradient(k?0:0,k?0:-2,k?w:5,k?0:h)
    if(k) {
      g.addColorStop(0,'#3b56ba')
      g.addColorStop(.46,'#4966cc')
      g.addColorStop(.64,'#d7d6e5')
      g.addColorStop(1,'#dadad9')
    } else {
      g.addColorStop(0,'#153a9f')
      g.addColorStop(.53,'#1981cf')
      g.addColorStop(1,'#13cbf6')
    }
    d.fillStyle=g;d.fillRect(0,0,w,h)
  }
  if(l.stamp) {
    // 贴纸文字背后的色网与斜线按原图坐标延伸，蒙版以外仍由游戏绘制。
    d.save()
    d.translate(-l.x,-l.y)
    const s=l.stamp
    if([3,4,5,6,7,8,9,10,13,14].includes(s)) {
      d.fillStyle=s===3?'#b141c630':'#ffffff1f'
      const step=s===3?7:3
      for(let k=0;k<68;k+=step) for(let u=(k/step%2)*step/2;u<144;u+=step) {
        d.beginPath()
        d.arc(u,k,s===3?1.32:.62,0,2*Math.PI)
        d.fill()
      }
    }
    if(s===6||s===12) {
      d.strokeStyle=s===6?'#7287eb5a':'#ffffff58'
      d.lineWidth=.7
      if(s===6)d.setLineDash([4,4])
      for(let k=-80;k<196;k+=s===12?18:64){
        d.beginPath()
        d.moveTo(k,0)
        d.lineTo(k+68,68)
        if(s===12){d.moveTo(k,0);d.lineTo(k-68,68)}
        d.stroke()
      }
    }
    if(s===4) {
      d.fillStyle='#ffffff'
      d.beginPath()
      d.arc(28,66,58,0,2*Math.PI)
      d.fill()
      d.strokeStyle='#ffb2c4'
      d.lineWidth=3
      d.beginPath()
      d.arc(28,66,64,0,Math.PI*2)
      d.stroke()
    }
    if(s===11) {
      d.strokeStyle='#9cbbd3'
      d.lineWidth=5
      d.beginPath()
      d.moveTo(42,5)
      d.bezierCurveTo(21,15,14,23,9,39)
      d.stroke()
      d.beginPath()
      d.moveTo(134,30)
      d.quadraticCurveTo(132,43,104,58)
      d.stroke()
      d.fillStyle='#9cbbd3'
      d.beginPath()
      d.moveTo(108,15)
      d.lineTo(123,23)
      d.lineTo(119,16)
      d.fill()
    }
    if(s===12) {
      d.fillStyle='#d2deef'
      d.strokeStyle='#699bc8'
      d.lineWidth=1
      d.beginPath()
      d.moveTo(113,61)
      d.lineTo(117,37)
      d.lineTo(144,42)
      d.lineTo(144,66)
      d.fill()
      d.stroke()
    }
    if(s===8) {
      d.fillStyle='#ffffff'
      d.beginPath()
      d.ellipse(101,32,43,59,0,0,2*Math.PI)
      d.fill()
    }
    if(s===7&&l.x>70) {
      d.fillStyle='#ff5577'
      d.beginPath()
      d.moveTo(95,40)
      d.lineTo(116,35)
      d.lineTo(135,11)
      d.lineTo(144,10)
      d.lineTo(144,51)
      d.lineTo(95,51)
      d.fill()
    }
    d.restore()
  }
  if(l.paper) {
    // 表格底纹按坐标生成，有折痕的栏位在折线下方恢复亮色。
    const [fold,limit]=l.paper
    for(let y=0;y<h;y++) {
      const shade=fold && y<fold ? Math.max(0,9-(fold-1-y)) : 0
      d.fillStyle=y<limit?'#ffffff':'#f7ffff'
      d.fillRect(0,y,w,1)
      d.fillStyle=y<limit?'#f7ffff':'#effbff'
      for(let x=y%2;x<w;x+=2) d.fillRect(x,y,1,1)
      d.fillStyle='#f7fbff'
      for(let x=(y*3)%5;x<w;x+=5) d.fillRect(x,y,1,1)
      if(shade) {
        d.fillStyle='rgba(36,42,53,'+(shade*.006)+')'
        d.fillRect(0,y,w,1)
      }
    }
  }
  if(tint) {
    const g=d.createLinearGradient(0,0,w,0)
    tint.forEach((color,i)=>g.addColorStop(i/(tint.length-1),'#'+color))
    d.fillStyle=g
    d.fillRect(0,0,w,h)
  }
  if(grain) {
    const [step,color,period]=grain
    d.fillStyle='#'+color
    for(let i=0;i<h;i+=step) {
      if(period) {
        for(let j=(i/step%2)*period/2;j<w;j+=period) d.fillRect(j,i,1,1)
      } else d.fillRect(0,i,w,1)
    }
  }
  if(l.weave) {
    d.fillStyle='#ffffff54'
    if(l.weave==='stripe') {
      d.transform(1,0,-.65,1,0,0)
      for(let u=-8;u<w+h;u+=13) d.fillRect(u,0,5,h)
      d.transform(1,0,.65,1,0,0)
    } else {
      for(let x=0;x<w;x+=4) for(let y=0;y<h;y+=4) d.fillRect(x,y,1.45,1.45)
      if(l.weave==='blue') {
        d.fillStyle='#ffffff85'
        d.fillRect(0,15,w,1)
      }
    }
  }
  if (l.inkStars) {
    d.save()
    for (const [u,v,r] of l.inkStars) {
      d.beginPath()
      d.moveTo(u-1,v-r)
      d.quadraticCurveTo(u,v-1,u+r,v+1)
      d.quadraticCurveTo(u,v+1,u+1,v+r)
      d.quadraticCurveTo(u,v+1,u-r,v-1)
      d.quadraticCurveTo(u-1,v-1,u-1,v-r)
      d.strokeStyle='#262329';d.lineWidth=1.7;d.stroke()
    }
    d.restore()
  }
  if(l.plaque) {
    // 梯形和斜纹按 280×40 徽章的绝对坐标接回切口，不盖住两端的原徽标。
    d.save()
    d.translate(-l.x,-l.y)
    if(l.fabric) require('./award.cjs')(d,l)
    if(l.grainTitle) {
      d.fillStyle='#ffffff42'
      for(let x=1;x<280;x+=4)for(let y=2;y<40;y+=4)d.fillRect(x,y,1.18,1.28)
    }
    if(l.plaque==='aura') {
      d.save()
      d.translate(140,18)
      d.scale(1,.235)
      const grad=d.createRadialGradient(0,0,2,0,0,94)
      for(const [r,c] of [[0,'#ffffff'],[.48,'#d7ffff'],[.84,'#23e6e1'],[1,'#0099cb']])grad.addColorStop(r,c)
      d.fillStyle=grad
      d.fillRect(-140,-100,280,200)
      d.restore()
      d.fillStyle='#ffffff55'
      for(let x=1;x<280;x+=4)for(let y=2;y<40;y+=4)d.fillRect(x,y,1.5,1.4)
    }
    if(l.plaque==='mesh') {
      d.fillStyle='#99999925'
      for(let x=0;x<280;x+=4)for(let y=1;y<40;y+=4)d.fillRect(x,y,1.1,1.1)
    }
    if(l.plaque==='spectrum') {
      d.fillStyle='#c34a2924'
      for(let x=2;x<280;x+=9)d.fillRect(x,0,1,40)
      for(let y=1;y<40;y+=9)d.fillRect(0,y,280,1)
      d.fillStyle='#ffffff48'
      for(let x=1;x<280;x+=4)for(let y=2;y<40;y+=4)d.fillRect(x,y,1.5,1.4)
      d.fillStyle='#ffffff78'
      d.fillRect(0,19,280,1.8)
      d.fillStyle='#ffffff'
      d.strokeStyle='#906432'
      d.lineWidth=1.1
      d.beginPath()
      d.moveTo(36,0);d.lineTo(87,0);d.lineTo(72,9);d.lineTo(36,9)
      d.closePath();d.fill();d.stroke()
      d.beginPath()
      d.moveTo(205,31);d.lineTo(255,31);d.lineTo(255,40);d.lineTo(218,40)
      d.closePath();d.fill();d.stroke()
    }
    if(l.plaque==='year') {
      d.fillStyle='#ffecd3'
      for(let u=4;u<280;u+=9) for(let v=0;v<40;v+=9) if(((u-4+v)/9)%2===0) d.fillRect(u,v,9,9)
      d.fillStyle='#d7200a'
      d.beginPath()
      d.moveTo(30,21)
      d.bezierCurveTo(64,35,148,36,230,32)
      d.lineTo(230,40)
      d.lineTo(30,40)
      d.fill()
      d.fillStyle='#ff9751'
      d.fillRect(237,26,24,3)
      d.fillRect(245,20,19,3)
      d.fillRect(248,13,7,14)
      d.fillRect(242,11,29,3)
    }
    if(l.plaque==='ranch') {
      d.fillStyle='#469428'
      d.beginPath()
      d.moveTo(0,8)
      d.lineTo(124,38)
      d.lineTo(0,38)
      d.fill()
      d.fillStyle='#3e9021'
      d.fillRect(0,32,280,4)
      d.fillStyle='#efefef'
      d.beginPath()
      d.moveTo(190,34)
      d.lineTo(227,6)
      d.lineTo(248,34)
      d.fill()
      d.fillStyle='#ffffff35'
      for(let i=0;i<280;i+=4) for(let j=2;j<40;j+=4)d.fillRect(i,j,1,1)
    }
    if(l.plaque==='stripe'||l.plaque==='marine') {
      d.save()
      d.transform(1,0,-.63,1,0,0)
      d.fillStyle=l.plaque==='marine'?'#0933b546':'#7e103542'
      for(let u=-2;u<320;u+=11.12) d.fillRect(u,0,3.5,40)
      d.restore()
    }
    if(['grid','gold','metal','light'].includes(l.plaque)) {
      d.fillStyle='#2c132522'
      for(let u=1;u<280;u+=16) d.fillRect(u,0,1,40)
      for(let v=1;v<40;v+=16) d.fillRect(0,v,280,1)
    }
    if(['blue','light','grid','metal'].includes(l.plaque)) {
      d.fillStyle=l.plaque==='light'?'#ffffff1a':'#ffffff57'
      for(let u=1;u<280;u+=4) for(let v=2;v<40;v+=4) d.fillRect(u,v,1.65,1.5)
      d.fillStyle='#ffffff73'
      d.fillRect(0,19,280,2)
    }
    if(['gold','light','metal'].includes(l.plaque)||l.fabric==='yellow'&&l.dial) {
      const metal=l.plaque==='metal'
      d.lineWidth=1.3
      d.strokeStyle=metal?'#645468':'#956735'
      d.fillStyle=metal?'#babbd0':'white'
      const frame=(x,y,dx,dy)=>{
        d.save()
        d.translate(x,y)
        d.scale(dx,dy)
        d.beginPath()
        d.moveTo(0,0)
        d.lineTo(78,0)
        d.lineTo(61,9)
        d.lineTo(0,9)
        d.fill()
        d.stroke()
        d.restore()
      }
      if(!l.fabric) frame(0,0,1,1)
      if(l.dial) {
        // 原文与左端徽记重叠，仅在清字带内续接断开的铜线。
        d.save()
        d.translate(20,20)
        const silver=l.dial==='silver'
        const base=d.createLinearGradient(4,-15,-5,15)
        base.addColorStop(0,'#ffffff')
        base.addColorStop(1,silver?'#565174':'#fffdf8')
        d.fillStyle=base
        d.strokeStyle=silver?'#393852':'#987536'
        d.lineWidth=1
        d.beginPath()
        d.arc(0,0,18.5,0,Math.PI*2)
        d.fill()
        d.stroke()
        d.strokeStyle=silver?'#d2bd68':'#ac8b42'
        d.lineWidth=2.1
        for(let i=0;i<3;i++) {
          d.beginPath(); d.moveTo(0,0); d.lineTo(0,-18); d.stroke()
          d.rotate(2*Math.PI/3)
        }
        d.beginPath()
        d.arc(0,0,4.6,0,Math.PI*2)
        d.fillStyle='#ffdd14'
        d.lineWidth=.9
        d.fill()
        d.stroke()
        d.restore()
      }
      if(!l.fabric) frame(280,40,-1,-1)
    }
    d.restore()
  }
  if(l.seal) {
    d.strokeStyle='#ffffff'
    d.lineWidth=1.2
    d.beginPath()
    d.roundRect(1,1,w-2,h-2,w*.47)
    d.stroke()
  }
  d.restore()
}

function sparkle(d,points) {
  for(const [x,y,r,len=0] of points||[]) {
    d.save()
    d.translate(x,y)
    d.fillStyle='white'
    d.shadowBlur=r
    d.shadowColor='#7395ff'
    d.beginPath()
    for(let i=0;i<8;i++) {
      const a=i*Math.PI/4,u=i%2?r*.42:r
      d.lineTo(u*Math.cos(a),u*Math.sin(a))
    }
    d.fill()
    if(len) {
      d.beginPath()
      d.moveTo(-len,len*.57)
      d.lineTo(len*.72,-len*.42)
      d.lineTo(-len+2,len*.57+1.3)
      d.fill()
    }
    d.restore()
  }
}

// 名牌的蓝紫色字面有白色内沿和网点，外侧深色线、白边及透明通道不加网。
// 用文字自身的不透明色区测到内边缘的距离，网点以整张贴图坐标定位。
function halftone(pixels,l) {
  const {w,h}=l
  const fill=new Uint8Array(w*h)
  for(let i=0;i<fill.length;i++) {
    const k=i*4
    fill[i]=pixels[k+3]>245 && pixels[k+2]>225 && Math.min(pixels[k],pixels[k+1])<222
  }
  const offsets=[]
  for(let y=-2;y<=2;y++) for(let x=-2;x<=2;x++) {
    if(x*x+y*y<=5) offsets.push([x+y*w,x*x+y*y])
  }
  for(let y=2;y<h-2;y++) for(let x=2;x<w-2;x++) {
    const i=y*w+x
    if(!fill[i]) continue
    let dist=9
    for(const [off,d] of offsets) if(!fill[i+off]) dist=Math.min(dist,d)
    const u=(l.x+x)%3, v=(l.y+y)%3
    const dot=(u===0 && v===0 || u===2 && v===1)
    const amount=(dist<=2 ? .34 : dist<=5 ? .16 : 0)+(dot ? .105 : 0)
    for(let j=i*4;j<i*4+3;j++) pixels[j]+=Math.round((255-pixels[j])*amount)
  }
}

// 蓝色登场小标题的点阵只在字面内生效。微光用新字的透明度做两次可分离模糊。
function stageName(pixels,l) {
  const {w,h}=l
  let a=Float32Array.from({length:w*h},(_,i)=>pixels[i*4+3]/255)
  for(let pass=0;pass<2;pass++) for(const horizontal of [true,false]) {
    const b=new Float32Array(a.length)
    for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
      let sum=0
      for(let d=-2;d<=2;d++) {
        const u=horizontal ? x+d : x, v=horizontal ? y : y+d
        if(u>=0 && u<w && v>=0 && v<h) sum+=a[v*w+u]
      }
      b[y*w+x]=sum/5
    }
    a=b
  }
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
    const i=y*w+x, j=i*4, ink=pixels[j+3]/255
    const glow=.56*a[i]*(1-ink), opacity=ink+glow
    if(!opacity) continue
    const u=x+l.x,v=y+l.y
    const dot=!(v%2) && (u+v/2)%2===0
    if(l.magenta) {
      pixels[j]=Math.round(((dot?230:221)*ink+232*glow)/opacity)
      pixels[j+1]=Math.round(((dot?53:36)*ink+107*glow)/opacity)
      pixels[j+2]=221
      pixels[j+3]=Math.round(opacity*255)
      continue
    }
    pixels[j]=Math.round(((dot ? 99 : 89)*ink+136*glow)/opacity)
    pixels[j+1]=Math.round(((dot ? 103 : 119)*ink+153*glow)/opacity)
    pixels[j+2]=255
    pixels[j+3]=Math.round(opacity*255)
  }
}

function feather(pixels,l) {
  const {w,h}=l
  const [edgeX,edgeY,low=0]=l.fade || [Math.min(8,h*.16),Math.min(8,h*.16),.55]
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
    const u=Math.min(1,(Math.min(x,w-1-x)+.5)/edgeX,(Math.min(y,h-1-y)+.5)/edgeY)
    const i=(y*w+x)*4+3
    pixels[i]=Math.round(pixels[i]*(low+(1-low)*u))
  }
}

// 纹理保存直通 Alpha。双线性过滤会插值透明像素的 RGB，图集还会把 2×2
// 像素合为一个 Alpha 样本。向透明侧延续外缘颜色，不让透明黑污染字边。
function bleedRGB(p,w,h,depth=2) {
  const n=w*h, radius=new Uint8Array(n)
  for(let i=0;i<n;i++) if(p[i*4+3]>0) radius[i]=1
  for(let band=1;band<=depth;band++) {
    for(let i=0;i<n;i++) {
      if(radius[i]) continue
      const left=i%w===0, right=i%w===w-1
      let near=-1, best=0
      for(let v=-1;v<=1;v++) for(let u=-1;u<=1;u++) {
        if((left && u<0)||(right && u>0)) continue
        const j=i+v*w+u
        if(radius[j]!==band) continue
        const score=(!u||!v?512:0)+1+p[j*4+3]
        if(score>best){best=score;near=j}
      }
      if(near<0) continue
      radius[i]=band+1
      for(let k=0;k<3;k++)p[i*4+k]=p[near*4+k]
    }
  }
  return p
}

// 先按字形覆盖率生成柔光，再转回直通 Alpha。低透明度处用指定的边光色，
// 避免在 2×2 共用色度和透明度的文字边沿放大预乘量化误差。
function bloom(p,l) {
  const [color,radius,gain,backdrop,opacity=1]=l.bloom
  const w=l.w,h=l.h,n=w*h,strip=new Float32Array(n)
  const base=typeof backdrop==="string"?backdrop.match(/../g).map(x=>parseInt(x,16)):[0,0,0]
  const rgb=color.match(/../g).map(x=>parseInt(x,16))
  const kernel=[]
  for(let u=-Math.ceil(radius*3);u<=Math.ceil(radius*3);u++)
    kernel.push([u,Math.exp(-.5*(u/radius)**2)])
  const scale=1/kernel.reduce((a,b)=>a+b[1],0)
  for(let y=0;y<h;y++)for(let x=0;x<w;x++) {
    let a=0
    for(const [u,r]of kernel)if(x+u>=0 && x+u<w)a+=p[(y*w+x+u)*4+3]*r
    strip[y*w+x]=a*scale/255
  }
  for(let y=0;y<h;y++)for(let x=0;x<w;x++) {
    let blur=0
    for(const [u,r]of kernel)if(y+u>=0 && y+u<h)blur+=strip[(y+u)*w+x]*r
    const j=(y*w+x)*4,ink=p[j+3]/255,halo=(1-ink)*Math.min(1,blur*scale*gain)
    const alpha=backdrop?opacity+(1-opacity)*(halo+ink):halo+ink
    for(let c=0;c<3;c++)p[j+c]=alpha?Math.round((p[j+c]*ink+rgb[c]*halo+base[c]*opacity*(1-halo-ink))/alpha):0
    p[j+3]=Math.round(alpha*255)
  }
}

module.exports={bloom,paintText,texture,sparkle,feather,halftone,stageName,bleedRGB}
