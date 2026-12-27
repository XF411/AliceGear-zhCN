// 局部字版的坐标相对清字区，复合标题的各行可分别指定字距、配色和边线。
const assert = require('node:assert/strict')

function paintText(d, l, styles, paint, ss) {
  const parts=l.runs || [{...l, box:l.box || [0,0,l.w,l.h]}]
  assert.equal(parts.map(p=>p.text).join('|'),l.text)
  for (const p of parts) {
    const [x,y,w,h]=p.box
    assert(x>=0 && y>=0 && x+w<=l.w && y+h<=l.h && w>0 && h>0,l.text)
    d.save()
    d.beginPath()
    d.rect(x,y,w,h)
    d.clip()
    const [ink,edge,weight,skew=0,thickness=.08,shade,glow]=styles[p.style || l.style]
    const italic=p.slant??skew
    const lines=p.text.split('|')
    const lh=p.leading??h/lines.length
    const outline=p.stroke===undefined?edge:p.stroke
    const bleed=(outline?(p.thick??thickness):0)+(p.rim?p.rim[1]:0)
    const face=p.face || (weight>=780?840:weight>=550?650:450)
    if(p.hand) assert(Object.hasOwn(require('./hands.json'),p.hand),p.text)
    d.font='100px '+(p.hand?'Hand'+p.hand:'Ui'+face)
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
      const mw=max-min,mh=top+bottom
      const pad=p.pad??.6
      const sy=Math.min((p.size||300)/100,(lh-pad*2)/(mh+bleed*200+(shade?4:0)),(w-pad*2)/(mw*.45+bleed*200+mh*italic))
      const sx=Math.min((w-pad*2-sy*italic*mh)/(mw+bleed*200),sy*(p.wide||1.18))
      assert(sx>0 && sy>0 && [450,650,840].includes(face),s)
      const start=p.left?x+pad+sx*bleed*100+italic*sy*mh/2:x+(w-mw*sx)/2
      d.save()
      d.translate(start,y+(h-lines.length*lh)/2+lh*(line+.5)+(p.dy||0)-(shade?sy*2:0))
      if(p.rise) d.translate(0,p.rise/2)
      d.transform(sx,-(p.rise||0)/mw,-italic*sy,sy,0,0)
      const by=(top-bottom)/2
      d.lineJoin='round'
      if(glow) { d.shadowBlur=(p.halo??lh*.1)*ss; d.shadowColor='#'+glow }
      const draw=([ch,u,advance,factor],fn,y0)=>{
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
        d.strokeStyle=paint(d,color,-mh/2,mh)
        d.lineWidth=width*200
        for(const g of glyphs) draw(g,'strokeText',y0)
      }
      if(shade) stroke(shade,bleed,4)
      if(p.rim) stroke(p.rim[0],bleed,0)
      if(outline) stroke(outline,p.thick??thickness,0)
      if(outline||p.rim) d.shadowBlur=0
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
        draw(glyphs[j],'fillText',0)
      }
      d.restore()
    }
    d.restore()
  }
}

function texture(d,l) {
  const {w,h,grain,tint}=l
  d.save()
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

function feather(pixels,l) {
  const {w,h}=l
  const [edgeX,edgeY,low=0]=l.fade || [Math.min(8,h*.16),Math.min(8,h*.16),.55]
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
    const u=Math.min(1,(Math.min(x,w-1-x)+.5)/edgeX,(Math.min(y,h-1-y)+.5)/edgeY)
    const i=(y*w+x)*4+3
    pixels[i]=Math.round(pixels[i]*(low+(1-low)*u))
  }
}

module.exports={paintText,texture,sparkle,feather}
