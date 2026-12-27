// 仅渲染文字层。构建不读取原图，测试图和已安装游戏也不是生成输入。
const fs = require('node:fs')
const path = require('node:path')
const crypto = require('node:crypto')
const zlib = require('node:zlib')
const assert = require('node:assert/strict')
const {GlobalFonts, createCanvas} = require('@napi-rs/canvas')
const root = path.resolve(__dirname, '../..')
const fontPath = process.argv[2]
assert(fontPath, '参数需要资源圆体 1.910 文件路径')
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(fontPath)).digest('hex'),
  'ee3f276c9f9ee77c726d4e9c88350a3de73fb297633c54d510971ee636dceb1e')
assert(GlobalFonts.registerFromPath(fontPath, 'RHR'))
const rules = require('./rules.json')
const styles = require('./styles.json')
const {paintText,texture,sparkle,feather}=require('./lettering.cjs')
const hands = require('./hands.json')
for(const [alias, spec] of Object.entries(hands)) {
  const file=path.join(process.env.ZH_HANDS || path.join(root,'dist','hands'),spec.file)
  assert.equal(crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'),spec.sha256)
  assert(GlobalFonts.registerFromPath(file,'Hand'+alias),spec.file)
}
for(const weight of [450,650,840]) {
  const face='Ui'+weight
  const file=path.join(process.env.ZH_FACES || path.join(root,'dist','faces'),face+'.otf')
  assert(GlobalFonts.registerFromPath(file,face),'请先运行 prepare_faces.py')
}

function paint(d, colors, y, h, width=0) {
  const list = colors.split('/')
  if (list.length === 1) return '#' + colors
  const g = width ? d.createLinearGradient(0,0,width,0) : d.createLinearGradient(0,y,0,y+h)
  list.forEach((color,i) => g.addColorStop(i/(list.length-1), '#'+color))
  return g
}

function render(layer) {
  let {w,h,text,style,bg,angle=0,scale=1,slice,pattern,size,left=false,leading=0,wide=1.19,dy=0,across=false,base,ruleFrom}=layer
  assert(!/[ぁ-ヿ]/u.test(text),text)
  const [fill,stroke,weight=850,italic=0,edge=.08,shade,glow] = styles[style]
  const ss = w*h>30000?2:4, canvas = createCanvas(w*ss,h*ss), d=canvas.getContext('2d')
  d.scale(ss,ss)
  if (base) {
    const [height, ...colors]=base
    d.fillStyle=paint(d,colors.join('/'),0,height)
    d.fillRect(0,0,w,height)
  }
  if (bg) {
    d.fillStyle=paint(d,bg,0,h,across?w:0)
    d.fillRect(0,0,w,h)
    if (pattern) {
      d.save()
      d.fillStyle='#ffffff33'
      if (pattern==='stripes') {
        d.transform(1,0,-.65,1,0,0)
        for (let x=-10;x<w+h;x+=12) d.fillRect(x,0,4,h)
      } else {
        for (let y=1;y<h;y+=3) for(let x=y%2*2;x<w;x+=4) d.fillRect(x,y,1.15,1.15)
      }
      d.restore()
      if (pattern!=='dots') {
        d.fillStyle='#ffffff82'
        d.fillRect(0,h/2,w,1)
      }
    }
  }
  if (slice) {
    const full=render({w,h:slice[1],text,style,bg,angle,scale})
    const part=createCanvas(w,h)
    part.getContext('2d').drawImage(full,0,-slice[0])
    return part
  }
  if (ruleFrom) {
    d.fillStyle='#afb5ba'
    d.fillRect(ruleFrom,Math.round(h*.6),w-ruleFrom-8,1)
  }
  texture(d,layer)
  const physicalW=w, physicalH=h
  if (layer.typeset) {
    paintText(d,layer,styles,paint,ss)
    sparkle(d,layer.stars)
    if(layer.crossbar) {
      const [y,color,thickness=2]=layer.crossbar
      d.fillStyle='#'+color
      d.fillRect(0,y,w,thickness)
    }
  } else {
    d.translate(w/2,h/2+dy)
    if(Math.abs(angle)===90) [w,h]=[h,w]
    d.rotate(angle*Math.PI/180)
    const lines=text.split('|')
    const line=leading?Math.min(leading,h/lines.length):h/lines.length
    const inset=(stroke?edge:0)+(glow?.04:0)+.045
    for (let i=0;i<lines.length;i++) {
      const s=lines[i]
      if (!s) continue
      d.save()
      d.font=weight+' 100px RHR'
      const m=d.measureText(s)
      const mh=m.actualBoundingBoxAscent+m.actualBoundingBoxDescent
      const mw=m.actualBoundingBoxLeft+m.actualBoundingBoxRight
      assert(mh>0 && mw>0, s)
      const sy=Math.min(size?size/100:3,line*(1-2*inset)/mh,(w-2)/(mw*.53))*scale
      const sx=Math.min((w-2-sy*(200*inset+100*italic))/mw,sy*(size?1:wide))
      assert(sx>0 && sy>0,s)
      d.translate(left ? (mw*sx-w)/2+5+sy*(100*inset+50*italic) : 0,(i+.5)*line-h/2)
      d.transform(sx,0,-sy*italic,sy,0,0)
      const x=(m.actualBoundingBoxLeft-m.actualBoundingBoxRight)/2
      const y=(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2
      d.lineJoin='round'
      if (glow) { d.shadowBlur=line*ss*.105; d.shadowColor='#'+glow }
      if (shade) {
        d.strokeStyle='#'+shade
        d.lineWidth=2*edge*100
        d.strokeText(s,x,y+6)
      }
      if (stroke) {
        d.strokeStyle=paint(d,stroke,-mh/2,mh)
        d.lineWidth=200*edge
        d.strokeText(s,x,y)
      }
      d.fillStyle=paint(d,fill,-mh/2,mh)
      d.fillText(s,x,y)
      d.restore()
    }
  }
  w=physicalW; h=physicalH
  const out=createCanvas(w,h), ctx=out.getContext('2d')
  ctx.imageSmoothingQuality='high'
  ctx.drawImage(canvas,0,0,w,h)
  return out
}

const chunks=[]
function str(s) {
  const b=Buffer.from(s)
  assert(b.length<256)
  chunks.push(Buffer.from([b.length]), b)
}
function u16(n) {
  assert(Number.isInteger(n))
  const b=Buffer.alloc(2)
  b.writeUInt16LE(n)
  chunks.push(b)
}
str('AGUI3')
u16(rules.length)
const names=new Set()
let count=0
for (const r of rules) {
  assert(!names.has(r.name))
  names.add(r.name)
  assert(/^[a-f0-9]{64}$/.test(r.hash))
  str(r.name); str(r.format); str(r.hash); str(r.chroma||'')
  u16(r.width); u16(r.height); u16(r.mips||1); u16(r.layers.length)
  for (const l of r.layers) {
    const {x,y,w,h}=l
    assert(w>0&&h>0&&x>=0&&y>=0&&x+w<=r.width&&y+h<=r.height,l.text)
    u16(x); u16(y); u16(w); u16(h)
    const c=render(l)
    const pixels=Buffer.from(c.getContext('2d').getImageData(0,0,w,h).data)
    assert(pixels.some(v=>v!==0),l.text)
    if (l.dim) {
      for(let i=0;i<pixels.length;i+=4) {
        const u=i/4%w/w
        const b=l.dim[0]+(l.dim[1]-l.dim[0])*Math.sin(Math.PI*u)
        for(let j=0;j<3;j++) pixels[i+j]=Math.round(pixels[i+j]*b)
      }
    }
    const mode={replace:0,vertical:1,horizontal:2,badge:3,cut:4,soft:5}[l.mode||'replace']
    assert(Number.isInteger(mode))
    if (mode===1) assert(y>0 && y+h<r.height)
    if (mode===2) assert(x>0 && x+w<r.width)
    if (r.format==='DXT1' || r.format==='DXT5') assert(((x|y|w|h)&3)===0)
    if (mode) assert(['ARGB4444','RGB565','RGBA32'].includes(r.format) || (mode===1 && r.format==='DXT1'))
    if (mode===4 || (mode===5 && l.mask)) {
      // 区域之外保留原像素。遮罩单独光栅化，以免携带原图采样值。
      const mask=createCanvas(w,h).getContext('2d')
      mask.beginPath()
      l.mask.forEach(([x,y])=>mask.lineTo(x,y))
      mask.closePath()
      mask.fill()
      const a=mask.getImageData(0,0,w,h).data
      for(let i=3;i<a.length;i+=4) {
        if(a[i]<128) pixels.fill(0,i-3,i+1)
        else if(mode===4 && !pixels[i]) pixels[i]=1
      }
    }
    if (mode===5) {
      assert(['RGB565','ARGB4444'].includes(r.format))
      feather(pixels,l)
    }
    u16(mode)
    const data=zlib.gzipSync(pixels,{level:8})
    const len=Buffer.alloc(4)
    len.writeUInt32LE(data.length)
    chunks.push(len,data)
    count++
    if (process.argv[3]) {
      const ctx=c.getContext('2d'), image=ctx.getImageData(0,0,w,h)
      image.data.set(pixels)
      ctx.putImageData(image,0,0)
      fs.writeFileSync(path.join(process.argv[3],count+'.png'),c.toBuffer('image/png'))
    }
  }
}
str('END')
fs.mkdirSync(path.join(root,'dist'),{recursive:true})
fs.writeFileSync(path.join(root,'dist/zhimages.pack'),Buffer.concat(chunks))
console.log(names.size+' 组图片，'+count+' 处文字')
