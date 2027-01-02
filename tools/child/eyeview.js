// 主観視点（人形の目から見た絵）の動画・一覧。右上に横から見た人形を小さく入れる。Playwright と ffmpeg が要る。
// node tools/child/eyeview.js three.min.js 動き.json 出力.(mp4|png) [速さ=1] [開始] [終わり] [枚数=24]
// 動き.json の eye＝コマごとの［目の点 xyz・見る点 xyz］（solve.py の gaze）。目は頭の向きから25°まで動き、それより先は頭が向くまで見えない、とする。
const {chromium}=require('playwright'),fs=require('fs'),os=require('os'),path=require('path'),{execFileSync}=require('child_process');
const R=path.join(__dirname,'../../'),[,,three,inp,out,sp='1',t0='0',t1='-1',n='24']=process.argv,c=JSON.parse(fs.readFileSync(inp)),rd=f=>fs.readFileSync(R+f,'utf8'),vid=out.endsWith('.mp4');
(async()=>{const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']}),W=vid?960:384,H=vid?540:216,p=await b.newPage({viewport:{width:1600,height:1200}});p.on('pageerror',e=>console.log('ERR',e.message));
await p.addScriptTag({path:three});for(const f of['models/child9/practical.js','models/child9/reference.js'])await p.addScriptTag({content:rd(f)});await p.addScriptTag({content:rd('lib/mannequin.js')+rd('lib/child.js')+rd('lib/childprops.js')});
await p.evaluate(([c,W,H,vid])=>{const T=THREE,V=T.Vector3,f=buildChild(T,()=>'#888888',{kind:'ref'}),sc=new T.Scene();sc.background=new T.Color('#dfe7ee');sc.add(f.root,new T.HemisphereLight(0xffffff,0x9fb0c0,.85));const d=new T.DirectionalLight(0xffffff,.55);d.position.set(2,4,2);sc.add(d);
 const g=new T.Mesh(new T.PlaneGeometry(40,40),new T.MeshLambertMaterial({color:'#bcd9ea'}));g.rotation.x=-Math.PI/2;sc.add(g);const gr=new T.GridHelper(20,40,0x8fb3c9,0xa9c9da);gr.position.y=.002;sc.add(gr);
 const J=Object.assign({},f.J_);['R','L'].forEach(s=>{const F=f.fingers[s];J['f0a'+s]=F.thumb.tb;J['f0b'+s]=F.thumb.tj;F.forEach((g,i)=>{J[`f${i+1}a${s}`]=g.base;J[`f${i+1}b${s}`]=g.j2;});});
 const PR=childProps(T,f,J);sc.add(PR.group);PR.show(c);
 // 頭とお面の面だけを外した形（自分の目からは自分の頭は見えない）
 const hid=[];f.root.traverse(o=>{if(!o.isSkinnedMesh)return;const k=o.skeleton.bones.indexOf(J.head),G=o.geometry,si=G.attributes.skinIndex,sw=G.attributes.skinWeight,ix=G.index.array,near=[];const hw=v=>{let s=0;for(let i=0;i<4;i++)if(si.array[v*4+i]===k)s+=sw.array[v*4+i]/(sw.normalized?255:1);return s;};
  for(let i=0;i<ix.length;i+=3)if(Math.max(hw(ix[i]),hw(ix[i+1]),hw(ix[i+2]))<.15)near.push(ix[i],ix[i+1],ix[i+2]);hid.push([G,G.index,new T.BufferAttribute(new ix.constructor(near),1)]);});
 const head=h=>hid.forEach(([G,a,b])=>G.setIndex(h?a:b));
 const r=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setSize(W,H);r.autoClear=false;document.body.innerHTML='';const cv=document.createElement('canvas');document.body.appendChild(cv);
 const cam=new T.PerspectiveCamera(68,W/H,.03,40),iw=Math.round(W*.27),ih=Math.round(H*.36),side=new T.PerspectiveCamera(30,iw/ih,.1,40),A=new T.Quaternion(),B=new T.Quaternion();
 window.draw=t=>{const x=Math.min(c.n-1,t*c.fps),a=Math.floor(x),b=Math.min(c.n-1,a+1),w=x-a,m=c.names.length+1,q=(o,j)=>{A.fromArray(c.q,(a*m+j)*4);B.fromArray(c.q,(b*m+j)*4);o.quaternion.copy(A.slerp(B,w).normalize());};c.names.forEach((k,j)=>J[k]&&q(J[k],j));q(f.body,m-1);f.body.position.fromArray([0,1,2].map(k=>c.p[a*3+k]*(1-w)+c.p[b*3+k]*w));
  f.root.updateMatrixWorld(true);PR.update(t);const e=[0,1,2,3,4,5].map(k=>c.eye[a*6+k]*(1-w)+c.eye[b*6+k]*w),E=new V(e[0],e[1],e[2]),hq=J.head.getWorldQuaternion(new T.Quaternion()),F=new V(0,0,1).applyQuaternion(hq),U=new V(0,1,0).applyQuaternion(hq),G=new V(e[3],e[4],e[5]).sub(E).normalize(),an=F.angleTo(G),mx=25*Math.PI/180;
  if(an>mx)G.copy(F).applyAxisAngle(new V().crossVectors(F,G).normalize(),mx);cam.position.copy(E);cam.up.copy(U);cam.lookAt(E.clone().add(G));
  r.setScissorTest(false);r.setViewport(0,0,W,H);r.clear();head(false);r.render(sc,cam);head(true);r.setScissorTest(true);r.setScissor(W-iw-8,H-ih-8,iw,ih);r.setViewport(W-iw-8,H-ih-8,iw,ih);r.clear();const M=c.com[a];side.position.set(M[0]+3.3,1,M[2]);side.lookAt(M[0],.8,M[2]);r.render(sc,side);return r.domElement;};
 window.sheet=ts=>{const nc=4;cv.width=W*nc;cv.height=H*Math.ceil(ts.length/nc);const x=cv.getContext('2d');ts.forEach((t,i)=>{x.drawImage(draw(t),(i%nc)*W,Math.floor(i/nc)*H);x.fillStyle='#000';x.font='14px sans-serif';x.fillText(t.toFixed(2),(i%nc)*W+4,Math.floor(i/nc)*H+15);});};
 window.one=t=>draw(t).toDataURL('image/jpeg',.92);},[c,W,H,vid]);
const s=+t0,e=+t1<0?(c.n-1)/c.fps:+t1;if(!vid){await p.evaluate(ts=>sheet(ts),Array.from({length:+n},(_,i)=>s+(e-s)*i/(n-1)));await p.locator('canvas').screenshot({path:out});}
else{const dir=fs.mkdtempSync(path.join(os.tmpdir(),'eye-')),N=Math.round((e-s)/sp*60);for(let i=0;i<=N;i++){const u=await p.evaluate(t=>one(t),s+i/60*sp);fs.writeFileSync(path.join(dir,String(i).padStart(4,'0')+'.jpg'),Buffer.from(u.split(',')[1],'base64'));}
 execFileSync('ffmpeg',['-y','-loglevel','error','-framerate','60','-i',path.join(dir,'%04d.jpg'),'-c:v','libx264','-pix_fmt','yuv420p','-crf','20',out]);fs.rmSync(dir,{recursive:true});}
await b.close();})();
