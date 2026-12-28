// 老式菜单的位图字。对本地授权字体逐字选择最清晰的点阵相位，再整倍数显示。
const {createCanvas}=require('@napi-rs/canvas')
const assert=require('node:assert/strict')
function glyph(ch,grid,weight) {
  const n=grid+2,c=createCanvas(n,n),d=c.getContext('2d')
  d.font='100px Ui'+weight
  const m=d.measureText(ch)
  const w=m.actualBoundingBoxRight+m.actualBoundingBoxLeft
  const h=m.actualBoundingBoxAscent+m.actualBoundingBoxDescent
  const size=Math.min(grid/Math.max(w,h),grid/91)
  let best,score=-Infinity
  for(let a=0;a<4;a++)for(let b=0;b<4;b++) {
    d.clearRect(0,0,n,n)
    d.save()
    d.translate((n-w*size)/2+a*.25-.375,(n-h*size)/2+b*.25-.375)
    d.scale(size,size);d.fillText(ch,m.actualBoundingBoxLeft,m.actualBoundingBoxAscent)
    d.restore()
    const src=d.getImageData(0,0,n,n).data
    let value=0
    for(let i=3;i<src.length;i+=4)value+=src[i]*src[i]
    if(value>score){score=value;best=src}
  }
  const out=[]
  for(let y=0;y<n;y++) for(let x=0;x<n;x++){
    const i=(y*n+x)*4+3,a=best[i]
    if(a>=111 || a>=69 && (a>best[i-4]&&a>=best[i+4] || a>best[i-n*4]&&a>=best[i+n*4])) out.push([x,y])
  }
  return out
}
module.exports=(d,l)=>{
  const {unit,grid,left,top,gap}=l.dots
  const text=[...l.text]
  assert(Number.isInteger(unit)&&unit>=1&&grid>=10&&grid<=18)
  const step=grid+gap
  const natural=step*unit
  const span=text.reduce((sum,c)=>sum+('()OS'.includes(c)?natural/2:natural),0)
  const origin=left??Math.floor((l.w-span)/2)
  let x=origin
  d.fillStyle='#'+l.fill
  for(const ch of text){
    const half='()OS'.includes(ch)
    const points=glyph(ch,grid,l.face)
    for(const [u,v]of points){
      const px=x+Math.round((u-.5)*(half?.64:1)*unit)
      const py=top+v*unit
      if(px>=0&&px+unit<=l.w&&py>=0&&py+unit<=l.h)d.fillRect(px,py,unit,unit)
    }
    if(ch==='O'||ch==='S')d.fillRect(x,top+(grid+1)*unit,Math.floor(.55*natural),unit)
    x+=half?natural/2:natural
  }
}
