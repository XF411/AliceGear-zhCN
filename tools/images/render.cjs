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
const allRules = require('./rules.json')
const patches = require('./patches.json')
// 任何小批量检查都必须提供独立文件名。正式路径只在清单完整时写入。
const partial = process.env.ZH_SAMPLE
const output = path.join(root,'dist/zhimages.pack')
const testPath = process.env.ZH_SAMPLE_FILE
if (partial) {
  assert(testPath && path.basename(testPath).endsWith('.sample'), '小批量预览只能写 .sample')
  assert(!fs.existsSync(testPath), '请为本次预览提供新文件')
}
const rules = allRules.filter(a=>!a.native && (!partial || new RegExp(partial).test(a.name)))
assert(allRules.length && (partial || allRules.length>=1225),'图片规则不足，请核对完整清单')
const sources=['rules.json','patches.json','approved.json','styles.json','hands.json','lettering.cjs','award.cjs','dotmenu.cjs','render.cjs','prepare_faces.py']
const sha = data => crypto.createHash('sha256').update(data).digest('hex')
const fingerprints = () => Object.fromEntries(sources.map(n=>[n,sha(fs.readFileSync(path.join(__dirname,n)))]))
const before=fingerprints()
if (!partial) {
  const lock=require('./approved.json')
  const ids=[...new Set(rules.flatMap(g=>g.layers.flatMap(l=>[l.ref||l.id,...(l.aliases||[])])))].sort()
  assert.equal(lock.version,4)
  assert.equal(rules.length,lock.groups)
  assert.equal(rules.reduce((n,g)=>n+g.layers.length,0),lock.layers)
  assert.equal(ids.length,lock.required)
  assert.equal(sha(ids.join('\n')),lock.ids,'未覆盖完整定稿')
}
const styles = require('./styles.json')
const {paintText,texture,sparkle,feather,halftone,stageName,bleedRGB}=require('./lettering.cjs')
const hands = require('./hands.json')
const serif = process.env.ZH_SERIF || path.join(process.env.WINDIR || '', 'Fonts', 'NotoSerifSC-VF.ttf')
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(serif)).digest('hex'),
  'a4aed9985a5916fbf6690456f8732a9fccd517938e353165d4142b4f11a39280','请指定约定版本的思源宋体 Noto Serif SC')
assert(GlobalFonts.registerFromPath(serif, 'UiSerif'))
for(const [alias, spec] of Object.entries(hands)) {
  const file=path.join(process.env.ZH_HANDS || path.join(root,'dist','hands'),spec.file)
  assert.equal(crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'),spec.sha256)
  assert(GlobalFonts.registerFromPath(file,'Hand'+alias),spec.file)
}
for(const weight of [450,650,840,900]) {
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
  if(layer.inkZone && !Number.isFinite(layer.blend)) {
    d.save()
    d.beginPath()
    for(const outline of layer.inkZone) {
      d.moveTo(...outline[0])
      for(const pair of outline.slice(1))d.lineTo(...pair)
      d.closePath()
    }
    d.clip()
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
    const full=render({...layer,h:slice[1],slice:null})
    const part=createCanvas(w,h)
    part.getContext('2d').drawImage(full,0,-slice[0])
    return part
  }
  if (ruleFrom) {
    d.fillStyle='#afb5ba'
    d.fillRect(ruleFrom,Math.round(h*.6),w-ruleFrom-8,1)
  }
  if (!Number.isFinite(layer.blend)) texture(d,layer)
  if(layer.inkZone && !Number.isFinite(layer.blend))d.restore()
  const physicalW=w, physicalH=h
  if (layer.typeset) {
    if(angle) {
      d.translate(w/2,h/2)
      d.rotate(angle*Math.PI/180)
      d.translate(-w/2,-h/2)
    }
    if(layer.dots) require('./dotmenu.cjs')(d,layer)
    else paintText(d,layer,styles,paint,ss)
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
  if (layer.blur) {
    assert(layer.blur>0 && layer.blur<=2)
    // 不透明的界面小图在滤镜取样越界时先垫同样的底色，避免边缘出现透明亮缝。
    if (bg && (!layer.mode || layer.mode==='replace')) {
      ctx.fillStyle=paint(ctx,bg,0,h,across?w:0)
      ctx.fillRect(0,0,w,h)
    }
    ctx.filter='blur('+layer.blur+'px)'
  }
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
// 补底层：只有相对位置，没有颜色。先画它，再叠中文。patch_ground.py 由本机原图算出来。
function writePatch(r,{box:[x,y,w,h],map}) {
  assert(['RGB565','ARGB4444'].includes(r.format) && x>=0 && y>=0 && x+w<=r.width && y+h<=r.height,r.name+' 补底范围')
  const data=zlib.inflateSync(Buffer.from(map,'base64'))
  assert.equal(data.length,4*w*h,r.name+' 补底数据')
  const kind=(u,v)=>u<x||v<y||u>=x+w||v>=y+h?0:data[4*((v-y)*w+u-x)+3]
  for(let i=0;i<w*h;i++) {
    const k=data[4*i+3]
    assert(k<=3,r.name)
    if(k===0||k===3) { assert(!data[4*i]&&!data[4*i+1]&&!data[4*i+2],r.name); continue }
    const bits=data.readUIntLE(4*i,3), u=x+i%w+(bits&4095)-2048, v=y+Math.floor(i/w)+(bits>>12)-2048
    assert(u>=0&&v>=0&&u<r.width&&v<r.height&&kind(u,v)===0,r.name+' 补底取样')
  }
  u16(x); u16(y); u16(w); u16(h); u16(41)
  const packed=zlib.gzipSync(data,{level:8}), size=Buffer.alloc(4)
  size.writeUInt32LE(packed.length)
  chunks.push(size,packed)
}
for(const name of Object.keys(patches)) assert(allRules.some(r=>r.name===name),name+' 没有对应的字层')
str('AGUI4')
u16(rules.length)
const names=new Set()
let count=0
for (const r of rules) {
  assert(!names.has(r.name))
  names.add(r.name)
  assert(/^[a-f0-9]{64}$/.test(r.hash))
  str(r.name); str(r.format); str(r.hash); str(r.chroma||'')
  const patch=patches[r.name]
  u16(r.width); u16(r.height); u16(r.mips||1); u16(r.layers.length+(patch?1:0))
  if (patch) writePatch(r,patch)
  const masks=new Map()
  for (const l of r.layers) {
    const {x,y,w,h}=l
    assert(w>0&&h>0&&x>=0&&y>=0&&x+w<=r.width&&y+h<=r.height,l.text)
    u16(x); u16(y); u16(w); u16(h)
    const blank=l.mode==='emptySlot'
    // 前景任务字样遮挡横排节目名。按整行排版后裁成两个互不重叠的有效片区。
    const c=blank?createCanvas(w,h):l.headline?createCanvas(w,h):render(l)
    if (l.insertBehind || l.headline) {
      const title=l.headline?l:r.layers.find(t=>t.id===l.insertBehind)
      const [a,b,rw,rh]=title.headline
      const under=render({...title,w:rw,h:rh})
      const d=c.getContext('2d')
      if(l.insertBehind) {
        d.drawImage(under,a-x,b-y)
        d.drawImage(render({...l,plate:null}),0,0)
      } else d.drawImage(under,a-x,b-y)
    }
    const pixels=Buffer.from(c.getContext('2d').getImageData(0,0,w,h).data)
    if(blank) {
      assert(r.format==='Alpha8' && l.text==='' && ((x|y|w|h)&1)===0)
      assert(!l.runs && !l.print && !l.typeset && !l.mask && !l.protect)
      if(l.bg==='000000') for(let j=3;j<pixels.length;j+=4) pixels[j]=255
    } else assert(pixels.some(v=>v!==0),l.text)
    if(l.halftone) halftone(pixels,l)
    if(l.newsprint) {
      for(let j=1;j<h;j+=3) for(let i=1+(j%2);i<w;i+=4) {
        const a=(i+j*w)*4+3
        pixels[a]=Math.round(pixels[a]*.55)
      }
    }
    if(l.accentTip) {
      const [x0,y0,x1,y1]=l.accentTip
      for(let v=y0;v<y1;v++) for(let u=x0;u<x1;u++) {
        const i=(v*w+u)*4
        if(pixels[i+3]>0 && u+v*.22>=x0+6) {
          pixels[i]=131; pixels[i+1]=27; pixels[i+2]=133
        }
      }
    }
    if(l.stageName) stageName(pixels,l)
    if(l.bloom) require('./lettering.cjs').bloom(pixels,l)
    if (Number.isFinite(l.blend)) {
      // 先单独给字加阴影，再将纹理接进旧字区域。避免给整片补底误加阴影。
      assert(l.erase && l.blend>0 && l.blend<=1 && !l.bg)
      const back=createCanvas(w,h).getContext('2d')
      for(const points of l.erase) {
        back.beginPath()
        for(const pair of points)back.lineTo(...pair)
        back.closePath()
        back.fill()
      }
      const data=back.getImageData(0,0,w,h)
      const edge=data.data
      back.clearRect(0,0,w,h)
      texture(back,l)
      const under=back.getImageData(0,0,w,h).data
      for(let i=0;i<edge.length;i+=4) {
        const front=pixels[i+3]/255
        const rear=(1-front)*l.blend*edge[i+3]*under[i+3]/65025
        if(!rear) continue
        for(let k=i;k<i+3;k++)
          pixels[k]=Math.round((pixels[k]*front+under[k]*rear)/(front+rear))
        pixels[i+3]=Math.round(255*(front+rear))
      }
    }
    if (l.vignette) {
      const [floor,center,power]=l.vignette
      for(let i=0;i<pixels.length;i+=4) {
        const u=(x+(i/4)%w+.5)/r.width
        const k=floor+(center-floor)*Math.pow(Math.sin(Math.PI*u),power)
        for(let j=0;j<3;j++) pixels[i+j]=Math.round(pixels[i+j]*k)
      }
    }
    if (l.dim) {
      for(let i=0;i<pixels.length;i+=4) {
        const u=i/4%w/w
        const b=l.dim[0]+(l.dim[1]-l.dim[0])*Math.sin(Math.PI*u)
        for(let j=0;j<3;j++) pixels[i+j]=Math.round(pixels[i+j]*b)
      }
    }
    const mode={replace:0,vertical:1,horizontal:2,badge:3,cut:4,soft:5,paperInk:6,headerInk:7,labelInk:8,plateInk:9,litInk:10,whiteInk:11,colorInk:12,dotsG:13,dotsB:14,dotsY:15,stripeP:16,aquaBand:17,pinkBand:18,jadeBand:19,sootInk:20,snowInk:21,badgeWash:22,oliveInk:23,readoutInk:24,ribbonInk:25,emptySlot:26,atlasInk:27,chalkInk:28,stageCaption:29,screenInk:30,poster:31,posterGold:32,posterRed:33,posterBlue:34,posterLight:35,outlinedInk:36,posterCyan:37,posterOrange:38,joinName:39,posterPrint:40}[l.mode||'replace']
    assert(Number.isInteger(mode))
    if (mode===0 && !l.bg && r.format!=='Mask8' && r.format!=='RGB565') bleedRGB(pixels,w,h,r.format==='Alpha8'?3:2)
    if (mode===1) assert(y>0 && y+h<r.height)
    if (mode===2) assert(x>0 && x+w<r.width)
    if (r.format==='DXT1' || r.format==='DXT5') assert(((x|y|w|h)&3)===0)
    if (mode && mode<26) assert(['ARGB4444','RGB565','RGBA32'].includes(r.format) || (mode===1 && r.format==='DXT1') || (mode===4 && r.format==='DXT5'))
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
        else if(mode===4 && !l.inkZone && !pixels[i]) pixels[i]=1
      }
    }
    if(l.stamp&&l.inkZone) {
      // 贴纸的纸面不透明，字形蒙版的边界不能在纸面上开出半透明切口。
      for(let j=3;j<pixels.length;j+=4)pixels[j]=pixels[j]>=128?255:0
    }
    if (mode===28) {
      assert(r.format==='DXT5' && r.name==='gacha_top_9005_2')
      // 顺着粉笔倾斜方向做疏密变化，固定种子保证重建结果相同。
      for(let v=0;v<h;v++) for(let u=0;u<w;u++) {
        const i=(v*w+u)*4+3
        // 粉笔短划方向和断点按局部坐标变化，复建时保持一致。
        const noise=(x,y)=>{
          let seed=Math.imul(x+1973*y+1727,0x45d9f3b)
          seed=Math.imul(seed^(seed>>>16),0x45d9f3b)
          return (seed>>>24)/255
        }
        const band=Math.floor((u+v*.21)/43)
        const slope=.21+.54*noise(band,7)
        const scan=Math.floor(v+(u%127)*slope+1.4*Math.sin(u*.21)+noise(u,v)*1.7)
        const chalk=noise(scan,band)*.56+noise(scan,Math.floor(u/9))*.23+noise(u,v)*.55
        pixels[i]=Math.round(pixels[i]*Math.min(1,Math.max(.06,1.43*chalk-.32)))
      }
    }
    if (mode===27) {
      assert(r.format==='Alpha8' && ((x|y|w|h)&1)===0 && l.mask && (l.bg || l.clearInk))
      const mask=createCanvas(w,h).getContext('2d')
      mask.beginPath()
      for(const [u,v] of l.mask)mask.lineTo(u,v)
      mask.closePath()
      mask.fill()
      const area=mask.getImageData(0,0,w,h).data
      if(l.clearInk) {
        // 有字的透明切片只在同一色度采样块内清字，0 保留，1 表示块内透明。
        bleedRGB(pixels,w,h,3)
        for(let i=3;i<pixels.length;i+=4)if(!pixels[i])pixels[i]=1
      }
      for(let v=0;v<h;v+=2) for(let u=0;u<w;u+=2) {
        const i=4*(v*w+u)
        if(area[i+3]+area[i+7]+area[i+w*4+3]+area[i+w*4+7]>=510) continue
        pixels.fill(0,i,i+8)
        pixels.fill(0,i+w*4,i+w*4+8)
      }
    }
    if (l.foreground) {
      // 内嵌截图中的箭头、指示条、手指和人物在文字之前，只裁去遮挡的部分。
      assert([1,2,4,6,7,8,9,10,11,12,24].includes(mode))
      const mask=createCanvas(w,h).getContext('2d')
      for (const outline of l.foreground) {
        mask.beginPath()
        for (const [u,v] of outline) mask.lineTo(u,v)
        mask.closePath()
        mask.fill()
      }
      const data=mask.getImageData(0,0,w,h).data
      for (let j=3;j<data.length;j+=4) if(data[j]>=120) pixels.set([1,2,3,0],j-3)
      assert(pixels.some((v,i)=>i%4===3 && v!==0),'文字被完全遮住 '+l.id)
    }
    if (l.protect) {
      assert(mode>=6 && mode<=12 || mode===28)
      for (const [u,v,b,t] of l.protect) {
        assert(u>=0&&v>=0&&b>0&&t>0&&u+b<=w&&v+t<=h)
        for (let row=v;row<v+t;row++) for (let col=u;col<u+b;col++) {
          const i=4*(row*w+col)
          assert(!pixels[i+3],l.id+' 中文压住图标')
          pixels.set([1,2,3,0],i)
        }
      }
    }
    if(l.veil) {
      // 称号左右的辉光逐渐衰减，不能切到徽标。
      assert(mode===22 && l.veil>0)
      const letters=render({...l,bg:null,plaque:null}).getContext('2d').getImageData(0,0,w,h).data
      for(let i=0;i<w*h;i++) {
        const u=i%w
        const t=letters[i*4+3]>10 || l.veilRight && u<l.veil && i<w*(h-1) ? 1 : Math.min(1,(Math.min(u,w-u-1)+.5)/l.veil)
        pixels[4*i+3]=Math.max(1,Math.round(255*t*t*(3-2*t)))
      }
    }
    if(l.guardInk) {
      // 背景与新字分开光栅化。只对背景标记分色规则，实际日文字迹由本地运行时识别。
      assert(mode===22 && [251,252].includes(l.guardInk))
      const fg=render({...l,bg:null,plaque:null,grainTitle:false}).getContext('2d').getImageData(0,0,w,h).data
      for(let k=3;k<pixels.length;k+=4)pixels[k]=fg[k]>2?255:l.guardInk
    }
    if(mode===39) {
      assert(r.format==='ARGB4444' && l.retained && l.x===0 && l.w===r.width)
      bleedRGB(pixels,w,h,2)
    } else if (mode>=31) {
      assert(['RGB565','ARGB4444','RGBA32'].includes(r.format) && !l.bg && !l.mask)
      // 仅对旧标题占用的多边形区域恢复背景。半透明新字在区域以外仍可正常叠印。
      const eraser=createCanvas(w,h).getContext('2d')
      if(l.erase) for(const poly of l.erase) {
        eraser.beginPath()
        for(const point of poly) eraser.lineTo(...point)
        eraser.closePath()
        eraser.fill()
      } else eraser.fillRect(0,0,w,h)
      const area=eraser.getImageData(0,0,w,h).data
      for(let j=3;j<pixels.length;j+=4) {
        // 在低位保存局部选区，保留 7 位字层透明度。
        pixels[j]=(pixels[j]&254)|(area[j]>=128?1:0)
      }
      if(l.keepSource){
        // 对局部旧字外的图案保留本机原色，不改变邻域的清字与插值结果。
        for(const [u,v,b,t] of l.keepSource){
          assert(u>=0&&v>=0&&b>0&&t>0&&u+b<=w&&v+t<=h)
          for(let row=v;row<v+t;row++) for(let col=u;col<u+b;col++){
            const j=4*(row*w+col)
            if(pixels[j+3]&1)pixels.set([1,2,3,1],j)
            else pixels.fill(0,j,j+4)
          }
        }
      }
    }
    if (mode===22) assert(r.format==="ARGB4444" && r.width===280 && r.height===40 && l.bg)
    if (mode>=6 && mode<22) assert(['RGB565','ARGB4444'].includes(r.format) && !l.bg && !l.mask)
    if (mode===5) {
      assert(['RGB565','ARGB4444'].includes(r.format))
      feather(pixels,l)
    }
    // 斜排说明的外接框能与前景相交，但其有效像素不能覆盖另一层。
    if(l.divide) {
      const [offset,slope,side]=l.divide
      assert(mode>=31 && l.releaseOverlap && Math.abs(side)===1)
      for(let v=0;v<h;v++)for(let u=0;u<w;u++)
        if(((v+y)<offset+(u+x)*slope?1:-1)===side)pixels[4*(v*w+u)+3]=0
    }
    if(l.releaseOverlap) {
      assert(l.mode==='cut'||mode>=31)
      masks.set(l,pixels)
      for(const other of r.layers) {
        if(l===other) continue
        for(let y0=Math.max(y,other.y);y0<Math.min(y+h,other.y+other.h);y0++)
        for(let x0=Math.max(x,other.x);x0<Math.min(x+w,other.x+other.w);x0++)
          if(pixels[((y0-y)*w+x0-x)*4+3]) {
            if(other.releaseOverlap && !masks.has(other)) continue
            assert(other.releaseOverlap && !masks.get(other)[((y0-other.y)*other.w+x0-other.x)*4+3],
              l.id+' 有效像素覆盖了 '+other.id+' '+x0+','+y0)
          }
      }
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
const bytes=Buffer.concat(chunks)
assert.deepEqual(before,fingerprints(),'渲染时源文件有变动，请重新构建')
if(partial) fs.writeFileSync(testPath,bytes,{flag:'wx'})
else {
  const meta=JSON.stringify({sources:before,groups:names.size,layers:count,sha256:sha(bytes)})
  const tmp=output+'.'+process.pid+'.tmp'
  fs.writeFileSync(tmp,bytes)
  fs.writeFileSync(tmp+'.json',meta)
  fs.renameSync(tmp,output)
  fs.renameSync(tmp+'.json',output+'.json')
}
console.log(names.size+' 组图片，'+count+' 处文字')
