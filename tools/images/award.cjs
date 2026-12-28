// 在称号原始坐标系内延长被字挡住的几何底纹。所有色带、点距和线宽均为排版参数。
module.exports = function award(d,l) {
  const key=l.fabric
  const rect=(x,y,w,h,c)=>{ d.fillStyle=c; d.fillRect(x,y,w,h) }
  const path=(c,p,width=0)=>{
    d.beginPath()
    for(const [x,y] of p) d.lineTo(x,y)
    if(width) {d.lineWidth=width;d.strokeStyle=c;d.stroke()}
    else {d.closePath();d.fillStyle=c;d.fill()}
  }
  const gradient=(colors,x=0,y=0,u=0,v=40)=>{
    const g=d.createLinearGradient(x,y,u,v)
    colors.split('/').forEach((c,i,a)=>g.addColorStop(i/(a.length-1),'#'+c))
    return g
  }
  const base=(colors,across=false)=>rect(0,0,280,40,across?gradient(colors,0,0,280,0):gradient(colors))
  const dots=(c,step=3,size=1)=>{
    for(let x=0;x<280;x+=step) for(let y=0;y<40;y+=step)rect(x,y,size,size,c)
  }
  const stripe=(c,step,t,skew,phase,y=0,h=40)=>{
    d.save();d.transform(1,0,skew,1,phase,0)
    for(let x=-50*step;x<100*step;x+=step)rect(x,y,t,h,c)
    d.restore()
  }
  const silk=(c,grid='#49265f19')=>{
    for(let x=8;x<280;x+=9)rect(x,0,1,40,grid)
    for(let y=8;y<40;y+=9)rect(0,y,280,1,grid)
    dots(c)
  }
  const band=(edge,metal)=>{
    d.save()
    if(edge){d.translate(280,40);d.scale(-1,-1)}
    const fill=metal?gradient('544e6d/e7e6f3/8785a4/fcfdfd',20,0,50,15):gradient('fffaf0/ffffff/fffcef',0,0,0,10)
    const p=[[21,0],[91,0],[75,9],[18,9]]
    path(fill,p)
    path(metal?'#53465a':'#8a6133',p.slice(1),.94)
    path('#fffbf7',[[69,8],[78,5],[85,3]],.9)
    d.restore()
  }
  const arc=(x,y,c)=>{
    d.save();d.translate(x,y)
    d.lineWidth=2.8;d.strokeStyle=c
    d.beginPath();d.arc(0,0,20.7,0,Math.PI*2);d.stroke()
    path(c,[[-10,12],[1,-16],[12,9]],2.7)
    path(c,[[-15,-8],[9,-8],[14,4],[-11,4]],2.2)
    d.restore()
  }
  if(l.dawn) {
    // 宙域渐变称号，左右徽标和外框保持原样，光带沿中心轴渐变到透明。
    base(l.dawn,true)
    for(let a=6;a<280;a+=9) rect(a,0,.75,40,'#4b47900a')
    for(let v=2;v<40;v+=9) rect(0,v,280,.75,'#4b47900a')
    rect(0,0,280,40,gradient('ffffff00/ffffff0c/ffffff4e/ffffff10/ffffff00'))
    rect(0,19,280,1.6,'#ffffff70')
    d.save();d.translate(140,20);d.scale(1,.14)
    const p=d.createRadialGradient(0,0,5,0,0,116)
    p.addColorStop(0,'#fffffffb')
    p.addColorStop(.54,'#ffffff9f')
    p.addColorStop(1,'#ffffff00')
    rect(-140,-110,280,220,p)
    d.restore()
  } else if(key==='yellow'||key==='ice'||key==='alloy'||key==='split'||key==='blue') {
    if(key==='yellow') {
      base('fff164/ffe325/ffee23/ffe122/ffef4b')
      silk('#fffff338','#ee791444')
      arc(253,26,'#ffffc8a5')
      band(false,l.silver);band(true,l.silver)
    }
    if(key==='ice'){
      base('24cdfe/47acff/506bff/714bed/694dfe/5567ff/40a7ff/21d6ff',true)
      silk('#fff8fd3d','#23036636')
      rect(0,20,280,2,'#ffffff49')
      band(false,false);band(true,false)
    }
    if(key==='blue') {
      base('079aff/0074ec/0048cf/0079fa/069fea')
      dots('#b4ffff88',4,1.5)
      rect(0,20,280,2,'#eaf6ff56')
      rect(0,22,280,3,'#eaf6ff1e')
    }
    if(key==='alloy'||key==='split'){
      if(key==='alloy')base(l.bg+'/' + l.bg +'/ffffff/'+l.bg+'/'+l.bg)
      if(key==='split')base(l.blend,true)
      silk('#ffffff30','#21045625')
      rect(0,9,280,2,'#feffff3f'); rect(0,19,280,2,'#ffffff55')
      if(key==='alloy'){band(false,true);band(true,true)}
    }
  } else if(['surf','raspberry','pastel','fruit'].includes(key)) {
    if(key==='surf')base('3fbfff/266bed/2548ea/3175f5')
    if(key==='raspberry')base('ffaacd/ff629c/ff8aae/ff5c8e')
    if(key==='pastel')base('ffaec1/ffedf2/fff0f5/ffebf0')
    if(key==='fruit')base('fb4661/ff7a83/ff9e9f/ffdbb0')
    stripe(({surf:'#0024a364',pastel:'#ff8dac61',raspberry:'#ee1b5372',fruit:'#ec112e70'})[key],11.2,3.82,-.618,1.3)
    dots('#ffffff35')
    if(key==='surf'||key==='raspberry'){
      rect(0,32.9,280,1.2,'#795534')
      rect(0,34,280,2,'#ffffff')
      rect(0,36,280,.8,'#be9065')
    }
    if(key==='raspberry')arc(23,26,'#fffdeb9f')
    if(key==='pastel')rect(0,33,280,6,'#ff5599')
  } else if(key==='honey') {
    rect(0,0,280,40,'#ffffff')
    for(const [u,v] of [[104,-3],[188,-4],[225,35],[248,20],[259,2],[276,25]]) {
      const coords=Array.from({length:6},(_,a)=>[u+16*Math.cos(a*Math.PI/3),v+14*Math.sin(a*Math.PI/3)])
      path(v<0?'#ffc4dd':'#ffabc9',coords)
      path('#fffdfd',coords,.8)
    }
    rect(0,29.6,280,5,'#fff8fa'); stripe('#df4884',6,3,-1,1,29.6,4.5)
  } else if(key==='mesh'||key==='redmesh'||key==='steel') {
    const steel=key==='steel'
    base(steel?'26202a/302936/1b1921':'ffffff/fafafa/efeff2')
    stripe(steel?'#9999cc47':'#9998ac3b',18,.8,1,2)
    for(let x=15;x<280;x+=18)rect(x,0,.9,40,steel?'#caccee38':'#878ba737')
    for(let y=11;y<40;y+=14)rect(0,y,280,.8,steel?'#caccee38':'#878ba737')
    if(key==='redmesh'){
      rect(0,32,280,4,'#222033')
      path('#c2184b',[[236,33],[265,4],[280,4],[280,40],[236,40]])
    } else {
      rect(0,32,280,4,steel?'#cc3366':'#5566ee')
      for(let i=0;i<3;i++) {
        let x=228+9*i
        path(steel?'#a79eac':'#ec317e',[[x,32],[x+27,5],[x+34,5],[x+6,32]])
      }
    }
  } else if(key==='sleigh'){
    base('ec2641/ba020e/9e030b/fe6757');stripe('#4a071633',20,9,-.66,8)
    dots('#fff48838',4)
    for(const x of [129,151,219])for(let i=0;i<6;i++) {
      let a=i*Math.PI/3
      path('#ffcc5d9a',[[x,18],[x+15*Math.sin(a),18+15*Math.cos(a)]],1.75)
    }
    rect(0,33,280,4,'#fff8e9')
  } else if(key==='dream') {
    base('da1c7e/ff68a8/ffc2d6/fff7ef')
    for(const [x,y] of [[83,6],[101,15],[185,11],[200,7]]) {
      d.save();d.translate(x,y);d.rotate(-.35)
      d.beginPath();d.moveTo(0,12);d.bezierCurveTo(-22,-1,-7,-15,0,-6);d.bezierCurveTo(7,-15,22,-1,0,12)
      d.fillStyle='#fff7ff49';d.fill();d.restore()
    }
    rect(0,34,280,4,'#301736')
  } else if(key==='check') {
    base('ffce95/fff1cc/fff3cd/ffe4a8')
    for(let y=0;y<40;y+=9)for(let x=0;x<280;x+=9)
      if((x+y)%18===0)rect(x,y,9,9,'#fffcf0')
    for(const x of [97,152,193]){
      for(let i=0;i<5;i++){
        const a=i*Math.PI*.4
        d.beginPath();d.arc(x+4*Math.sin(a), (x===193?21:5)+4*Math.cos(a),2.9,0,Math.PI*2)
        d.fillStyle='#ff8c4c93';d.fill()
      }
    }
    rect(0,33,280,4,'#ff5d1e')
  } else if(key==='plane') {
    rect(0,0,280,40,'#'+l.bg)
    dots('#ffffff11')
    stripe('#ffffff99',7.4,3.6,-1,2,5,4)
    rect(0,27,280,1,'#ffffff32')
  } else if(key==='snow') {
    base('8edfff/223781/41467b/6ea6d8/deffff')
    for(let j=0;j<52;j++){
      const x=(j*113)%280,y=(j*17)%28
      path('#ddfeff66',[[x,y],[x-16,y+10]],j%3+.45)
    }
    rect(0,34,280,3,'#ffffff')
  } else if(key==='confetti'){
    base('ffe4ef/fff6fa/ffebee')
    for(let i=0;i<85;i++)rect(i*83%280,(i*i*3+13*i)%32,2,3,['#ffda7488','#f7785688','#f487cfaa'][i%3])
    rect(0,33,280,4,'#fd558f')
  } else if(key==='mask'){
    base('200f47/28133e/6f1c58')
    dots('#ffdc8e66',3,.95)
    rect(0,33,280,1,'#ffe897')
  } else if(key==='quiz'){
    rect(0,0,280,40,'#e81360')
    path('#4338b2',[[65,32],[90,21],[129,20],[126,8],[196,3],[279,3],[279,36],[65,36]])
    path('#047ddb',[[130,33],[198,24],[228,13],[278,1],[278,35],[130,35]])
    dots('#fffdfa48')
    rect(0,32,280,4,'#100f18')
  } else if(key==='tyre') {
    base('1e1e1e/363636/17171a')
    for(let i=0;i<4;i++){
      rect(0,9+i*6,280,2.3,i%2?'#aaaaaa66':'#ffffff54')
      stripe('#0a0a0a99',7,1,-.55,1,9+i*6,2.7)
    }
    path('#f3f3f3',[[20,10],[35,14],[44,19],[49,21],[48,29],[43,30],[41,24],[34,23],[27,29],[22,26]])
    path('#171721',[[20,10],[35,14],[44,19],[49,21],[48,29]],1)
    d.fillStyle='#19181d';d.beginPath();d.arc(36,28,5.3,0,Math.PI*2);d.fill()
    d.fillStyle='#efefef';d.beginPath();d.arc(36,28,3,0,Math.PI*2);d.fill()
    rect(0,33,280,3,'#ffeef4')
  } else if(key==='love'){
    base('8b0736/2b091c/26091f/65012d')
    dots('#d742651a')
    d.strokeStyle='#f6aec8';d.lineWidth=3.2
    d.beginPath();d.moveTo(66,30);d.bezierCurveTo(86,22,124,5,152,16)
    d.bezierCurveTo(170,22,192,20,214,31);d.stroke()
    rect(0,33,280,6,'#e70050')
  } else if(key==='sunset'){
    base('b93121/fa5a21/ffbf4b/f28424')
    for(let j=0;j<6;j++) {
      const x=72+j*7
      path('#36172b',[[x,3],[x+17,32-j*2],[x+4,4]])
      path('#36172b',[[280-x,3],[280-x-19,30-j*2],[276-x,4]])
    }
    dots('#fff4cf60')
    rect(0,33,280,4,'#160a0c')
  } else if(key==='hill'){
    base('36eeed/3de4df/34cecd')
    path('#43a332',[[50,11],[102,15],[144,29],[230,39],[53,40]])
    path('#f0f2ea',[[131,36],[181,20],[193,8],[217,6],[219,34]])
    dots('#e4fedc59')
    rect(0,34,280,3,'#5bad33')
  } else if(key==='era'||key==='newEra'){
    base(key==='era'?'0baacb/4fd8ec/9ce8ef/f4fbef/ffffff':'6457ef/787ef5/d294f8/fff6ef/ffffff')
    const g=d.createLinearGradient(40,0,240,0)
    g.addColorStop(0,'#ffffff00');g.addColorStop(.18,'#ffffff99')
    g.addColorStop(.8,'#ffffff99');g.addColorStop(1,'#ffffff00')
    rect(0,0,280,40,g)
  } else if(key==='rainbow') {
    base('ff687b/ff7064/fe9940/ffd919/f4f414/b4ef3f/76ec8a/53eabc/30dddb',true)
    silk('#ffffff65','#48204d2e')
    path('#fffaf0',[[20,1],[130,1],[111,9],[20,9]])
    path('#fff9e8',[[178,32],[266,32],[266,37],[151,37]])
    path('#a47b62',[[18,9],[111,9],[130,1]],.8)
  } else if(key==='seaBlue'||key==='volley') {
    const volley=key==='volley'
    if(volley){
      base('46a7ee/3cacda/6ebdbb/75cdad/8ddebc')
      rect(0,0,280,5,'#eecc23')
      rect(0,5,280,1,'#ccad37')
    } else {
      base('243ff1/415bff/5aa4ff/55d4fd/59d4ff')
    }
    stripe(volley?'#03599532':'#1012b64b',12,4,-.48,4)
    dots('#ffffff65')
    if(volley) path('#fff9e8cc',[[148,6],[193,5],[243,17],[221,21]])
    rect(0,32,280,1,'#c8b088')
  } else if(key==='tree'){
    base('73baff/abcceb/bad5f1/e9e9ff/fbfeff')
    dots('#ffffff31')
    for(let j=0;j<38;j++){
      let x=(j*37+7)%278,y=6+j*11%26
      path('#ffe0e9ab',[[x,y],[x+3,y-1],[x+6,y+2],[x+4,y+2]])
    }
    rect(0,32,280,1,'#676677')
    rect(0,33,280,1,'#7889bb')
  } else if(key==='magenta'){
    base('442036/21141c/21131a/522031/ac1354')
    stripe('#07061261',15,8,-.58,1)
    dots('#ff458731')
  } else if(key==='frost'){
    base('f0ffff/c6dfff/acbaff/b794df/9976cf')
    stripe('#67329426',14,6,-.6,4)
    dots('#ffffff56')
    for(const [x,y,r] of [[83,11,4],[177,26,5],[116,27,2],[191,16,2]]){
      for(let i=0;i<3;i++){
        const u=r*Math.cos(i*Math.PI/3),v=r*Math.sin(i*Math.PI/3)
        path('#f7f7ffef',[[x-u,y-v],[x+u,y+v]],1)
      }
    }
  } else if(key==='rose'){
    base('c91561/e42d79/ff75ab/ffafc8/ffdae2')
    for(const [x,y] of [[72,7],[106,14],[131,16],[174,16],[217,6]]) {
      d.save();d.translate(x,y);d.rotate(-.27)
      d.beginPath();d.moveTo(0,12);d.bezierCurveTo(-22,-1,-7,-15,0,-6);d.bezierCurveTo(7,-15,22,-1,0,12)
      d.fillStyle='#fff7ff41';d.fill();d.restore()
    }
    dots('#fffde82a')
  } else if(key==='wind'){
    base('1d2864/263377/3b579a/82badc/c2f9ff')
    rect(0,0,280,40,gradient('5fd6ff00/72ecff26',99,0,190,0))
    for(let j=0;j<62;j++){
      const x=j*109%280,y=j*19%30
      path(j%3?'#cff4ff56':'#dbfbffae',[[x,y],[x-(j%6+1)*3,y+(j%6+1)*1.55]],j%2+.6)
    }
    dots('#d7e9ff27')
  } else if(key==='field'){
    base('33eadd/40eeee/27cdd1')
    path('#eeeef1',[[10,2],[70,1],[82,10],[126,10],[126,15],[70,12]])
    d.fillStyle='#329737'
    d.beginPath()
    d.moveTo(58,23);d.bezierCurveTo(96,25,127,44,172,33);d.lineTo(172,40);d.lineTo(56,40);d.fill()
    d.beginPath()
    d.moveTo(196,35)
    d.bezierCurveTo(202,29,201,21,215,18)
    d.bezierCurveTo(211,12,217,1,228,1)
    d.lineTo(244,28);d.lineTo(218,35)
    d.fillStyle='#eeeeed';d.fill()
    dots('#fefed558')
  } else if(key==='cocoa'){
    base('43212b/341620/39151e/35161f/471920')
    path('#ffccee',[[197,24],[201,24],[206,25],[212,25]],2.6)
    dots('#e3b08425')
  } else if(key==='stars'){
    base('1f103e/291243/58133f/921d65')
    dots('#ffd4a659',3,.93)
    for(const [x,y,r]of [[52,7,3],[72,24,2],[213,7,2],[228,27,4],[246,12,2],[95,6,2]]) {
      path('#fff0cd',[[x-r,y],[x-.7,y-.7],[x,y-r],[x+.7,y-.7],[x+r,y],[x+.7,y+.7],[x,y+r],[x-.7,y+.7]])
    }
  } else if(key==='flower') {
    base('ffe888/ffe57c/ffc578/ff6b9d/ff8cb6',true)
    rect(0,4,280,30,gradient('fffbfd13/ffffff7a/fffdf4fd/fffbd6/fffffebd/ffffff11',0,6,0,33))
    stripe('#ffffff38',8,2,-.45,0)
    dots('#fff7dc55')
  } else if(key==='sand') {
    base('e2cbab/fffbe9/e5d6bb')
    for(let j=1;j<44;j++){
      const x=j*127%280,y=j*31%38
      path(j%2?'#ccaa6c48':'#fffef2b9',[[x,y],[x+13,y+7],[x+5,y+14]])
    }
  }
}
