// Visi GLSL avoti vienuviet.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});
  const HEAD = '#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\nprecision highp sampler3D;\n';
  const S = (LL.shaders = {});

  S.full = HEAD + `
out vec2 vUv;
void main(){
  vec2 p = vec2((gl_VertexID<<1)&2, gl_VertexID&2);
  vUv = p; gl_Position = vec4(p*2.-1., 0., 1.);
}`;

  // ---------------------------------------------------------------- 3D lauka pārzīmēšana

  const RASTER_V = HEAD + `
uniform sampler2D tNodes;
uniform vec3 uMin; uniform float uVox; uniform ivec3 uDim; uniform int uCols; uniform float uBand;
vec4 node(int i, int k){ int x = (i%512)*3 + k; return texelFetch(tNodes, ivec2(x, i/512), 0); }
flat out float vZ;
out vec2 vP;
const vec2 Q[6] = vec2[6](vec2(0,0),vec2(1,0),vec2(0,1),vec2(0,1),vec2(1,0),vec2(1,1));
void place(vec3 lo, vec3 hi){
  // lo, hi vokseļos; katrs instances četrstūris ir viens slānis
  int layer = gl_VertexID/6; vec2 c = Q[gl_VertexID%6];
  float z0 = max(0., ceil(lo.z-.5)), z1 = min(float(uDim.z)-1., floor(hi.z-.5));
  float z = z0 + float(layer);
  if(z > z1){ gl_Position = vec4(2.,2.,2.,1.); vZ=0.; vP=vec2(0.); return; }
  vec2 a = clamp(floor(lo.xy), vec2(0.), vec2(uDim.xy)), b = clamp(ceil(hi.xy), vec2(0.), vec2(uDim.xy));
  vec2 p = mix(a, b, c);
  int iz = int(z);
  vec2 tile = vec2(iz%uCols, iz/uCols)*vec2(uDim.xy);
  int rows = (uDim.z + uCols - 1)/uCols;
  vec2 size = vec2(uCols*uDim.x, rows*uDim.y);
  gl_Position = vec4((tile+p)/size*2.-1., 0., 1.);
  vP = p*uVox + uMin.xy; vZ = (z+.5)*uVox + uMin.z;
}`;

  S.quadV = RASTER_V + `
layout(location=0) in uvec4 aIdx;
flat out vec3 A; flat out vec3 B; flat out vec3 C; flat out vec3 D;
flat out vec4 a1; flat out vec4 b1; flat out vec4 c1; flat out vec4 d1; flat out vec4 lim; flat out vec2 rim;
void main(){
  ivec4 i = ivec4(aIdx);
  vec4 A0=node(i.x,0), B0=node(i.y,0), C0=node(i.z,0), D0=node(i.w,0);
  A=A0.xyz; B=B0.xyz; C=C0.xyz; D=D0.xyz; rim=vec2(A0.w, D0.w);
  a1=node(i.x,1); b1=node(i.y,1); c1=node(i.z,1); d1=node(i.w,1); lim=node(i.x,2);
  float r = max(A0.w, D0.w)*1.15 + uBand;
  vec3 lo = min(min(A,B),min(C,D))-r, hi = max(max(A,B),max(C,D))+r;
  place((lo-uMin)/uVox, (hi-uMin)/uVox);
}`;

  S.quadF = HEAD + `
uniform float uK; uniform float uBand; uniform float uHole; uniform float uVox;
in vec2 vP; flat in float vZ;
flat in vec3 A; flat in vec3 B; flat in vec3 C; flat in vec3 D;
flat in vec4 a1; flat in vec4 b1; flat in vec4 c1; flat in vec4 d1; flat in vec4 lim; flat in vec2 rim;
out vec4 o;
vec3 cp(vec3 p, vec3 a, vec3 b, vec3 c){
  vec3 ab=b-a, ac=c-a, ap=p-a; float d1=dot(ab,ap), d2=dot(ac,ap);
  if(d1<=0.&&d2<=0.) return vec3(1,0,0);
  vec3 bp=p-b; float d3=dot(ab,bp), d4=dot(ac,bp);
  if(d3>=0.&&d4<=d3) return vec3(0,1,0);
  float vc=d1*d4-d3*d2;
  if(vc<=0.&&d1>=0.&&d3<=0.){ float v=d1/(d1-d3); return vec3(1.-v,v,0); }
  vec3 q=p-c; float d5=dot(ab,q), d6=dot(ac,q);
  if(d6>=0.&&d5<=d6) return vec3(0,0,1);
  float vb=d5*d2-d1*d6;
  if(vb<=0.&&d2>=0.&&d6<=0.){ float w=d2/(d2-d6); return vec3(1.-w,0,w); }
  float va=d3*d6-d5*d4;
  if(va<=0.&&(d4-d3)>=0.&&(d5-d6)>=0.){ float w=(d4-d3)/((d4-d3)+(d5-d6)); return vec3(0,1.-w,w); }
  float n=1./(va+vb+vc); return vec3(1.-(vb+vc)*n, vb*n, vc*n);
}
vec3 h3(vec2 p){ vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); q+=dot(q,q.yxz+33.33); return fract((q.xxy+q.yzz)*q.zyx); }
void main(){
  vec3 p = vec3(vP, vZ);
  vec3 w1 = cp(p,A,B,C), w2 = cp(p,A,C,D);
  vec3 q1 = A*w1.x+B*w1.y+C*w1.z, q2 = A*w2.x+C*w2.y+D*w2.z;
  float e1 = distance(p,q1), e2 = distance(p,q2);
  vec4 t; float e, r; vec3 wb=e1<e2?w1:w2;
  bool cut=(e1<e2?wb.x:wb.z)<=0.||(e1<e2?wb.z:wb.x)<=0.; // tuvākais punkts uz blakus šūnas robežas
  if(e1<e2){ e=e1; t=a1*w1.x+b1*w1.y+c1*w1.z; r=mix(rim.x,rim.y,w1.z); }
  else     { e=e2; t=a1*w2.x+c1*w2.y+d1*w2.z; r=mix(rim.x,rim.y,w2.y+w2.z); }
  // t = (u, q, pusplatums, karstums)
  float web = lim.x, front = lim.z, g = lim.w;
  float side = (1.-abs(t.x))*t.z, tip = (1.-t.y)*front, ed = min(side, tip);
  float edge = r*exp(-ed*ed/(r*r*1.1));
  // caurumi: apaļas šūnas plēves koordinātēs, izstieptas plūsmas virzienā
  vec2 h = vec2(t.x*t.z*1.15, t.y*front*.72)/uHole + g*7.3;
  float hd = 1e3; vec2 c = floor(h);
  for(int j=-1;j<=1;j++) for(int i=-1;i<=1;i++){
    vec2 k=c+vec2(i,j); vec3 n=h3(k);
    float rr = (n.z<.2 ? 0. : .22+.38*n.z)*lim.y*mix(.7,1.25,t.y);
    if(rr>0.) hd=min(hd, length(h-k-.5-(n.xy-.5)*.62)-rr);
  }
  hd *= uHole;
  // pie ietekas un malām plēve paliek vesela
  hd += .09*exp(-t.y*front/.07);
  float ribs = .0035*smoothstep(.06,.2,t.z)*(.5+.5*cos(t.x*13.+g))*t.y;
  float film = web + ribs + r*.62*exp(-hd*hd/(r*r*.8));
  film = mix(-uBand, film, smoothstep(-.006,.004,hd));
  float d = e - max(film, edge);
  if(d>uBand) discard;
  float w = exp(-uK*d)*(cut?.3:1.);
  o = vec4(w, w*t.w, w*(g+t.x*1.4), d);
}`;

  S.capV = RASTER_V + `
layout(location=0) in uvec2 aIdx;
flat out vec4 A; flat out vec4 B; flat out vec3 at; flat out vec2 kind;
void main(){
  ivec2 i=ivec2(aIdx); kind=node(i.x,2).xy;
  A=node(i.x,0); B=node(i.y,0); vec4 a1=node(i.x,1), b1=node(i.y,1); at=vec3(a1.w,b1.w,node(i.x,2).w);
  vec3 lo=min(A.xyz-A.w,B.xyz-B.w)-uBand, hi=max(A.xyz+A.w,B.xyz+B.w)+uBand;
  place((lo-uMin)/uVox,(hi-uMin)/uVox);
}`;
  S.capF = HEAD + `
uniform float uK; uniform float uBand; uniform float uVox;
in vec2 vP; flat in float vZ; flat in vec4 A; flat in vec4 B; flat in vec3 at; flat in vec2 kind; // kind = (0 blīvs, 0..1 porains, 2 čaula ; atvērums)
out vec4 o;
vec3 h33(vec3 p){ p=fract(p*vec3(.1031,.1030,.0973)); p+=dot(p,p.yxz+33.33); return fract((p.xxy+p.yxx)*p.zyx); }
// Attālums līdz tuvākajai porai. Lauks ir kopīgs visiem gabaliem, tāpēc poras turpinās cauri savienojumiem.
float pores(vec3 p, float c, float am){
  // pagriezts režģis un liela nobīde, lai poras nestāv rindās
  vec3 q=mat3(.36,.48,-.8,-.8,.6,0.,.48,.64,.6)*p/c+31.7, b=floor(q-.5); float d=1e3;
  for(int i=0;i<8;i++){ vec3 k=b+vec3(i&1,(i>>1)&1,i>>2), h=h33(k); d=min(d,length(q-k-.5-(h-.5)*.85)-(.27+.34*h.x)*am); }
  return d*c;
}
float smax(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return max(a,b)+h*h*k*.25; }
void main(){
  vec3 p=vec3(vP,vZ)-A.xyz, b=B.xyz-A.xyz;
  float h=clamp(dot(p,b)/max(dot(b,b),1e-8),0.,1.);
  float d=length(p-b*h)-mix(A.w,B.w,h);
  if(d>uBand) discard;
  vec3 wp=vec3(vP,vZ);
  if(kind.x>1.5){ // pārplīsis burbulis: plāna čaula ar caurumu
    float th=.0105; d=abs(d+th)-th; vec3 n=normalize(h33(vec3(at.z*7.1,at.z*3.3,at.z))-.5);
    d=smax(d,-(length(wp-A.xyz-n*A.w*.95)-A.w*.92*kind.y),.012);
  } else if(kind.x>0.){
    float c=max(1.,uVox/.0105); // rupjākā režģī (telefonā) poras ir lielākas, citādi tās aizpeld
    d=smax(d,-min(pores(wp,.094*c,kind.x),pores(wp+3.7,.046*c,kind.x*.92)),.006);
  }
  if(d>uBand) discard;
  d=max(d,-uBand);
  float w=exp(-uK*d);
  o=vec4(w,w*mix(at.x,at.y,h),w*at.z,d);
}`;

  // Atlants -> 3D tekstūra: gluds apvienojums un neliels izlīdzinājums, lai atspīdumi nelūztu.
  S.resolve = HEAD + `
uniform sampler2D tAtlas; uniform ivec3 uDim; uniform int uCols; uniform int uZ; uniform float uK; uniform float uBand;
layout(location=0) out vec4 oD; layout(location=1) out vec4 oA;
vec4 at(ivec3 c){ c=clamp(c,ivec3(0),uDim-1); return texelFetch(tAtlas, ivec2(c.z%uCols,c.z/uCols)*uDim.xy+c.xy, 0); }
float dist(vec4 v){ return v.x<=0. ? uBand : clamp(clamp(-log(v.x)/uK, v.w-.012, v.w), -uBand, uBand); }
void main(){
  ivec3 c=ivec3(ivec2(gl_FragCoord.xy), uZ);
  vec4 m=at(c), a=at(c+ivec3(1,0,0)), b=at(c-ivec3(1,0,0)), d=at(c+ivec3(0,1,0)), e=at(c-ivec3(0,1,0)), f=at(c+ivec3(0,0,1)), g=at(c-ivec3(0,0,1));
  float s=dist(m)*.34+(dist(a)+dist(b)+dist(d)+dist(e)+dist(f)+dist(g))*.11;
  vec4 t=m*2.+a+b+d+e+f+g;
  oD=vec4(s,0,0,1);
  oA=t.x>0. ? vec4(t.y/t.x,t.z/t.x,0,1) : vec4(0,0,0,1);
}`;

  // ---------------------------------------------------------------- viļņi un tvaiks

  S.wave = HEAD + `
uniform sampler2D tW; uniform vec2 uTexel; uniform vec4 uSrc[12]; uniform int uN; uniform vec4 uArea; uniform float uDamp;
in vec2 vUv; out vec4 o;
void main(){
  vec2 s=texture(tW,vUv).xy;
  float l=texture(tW,vUv-vec2(uTexel.x,0)).x, r=texture(tW,vUv+vec2(uTexel.x,0)).x, b=texture(tW,vUv-vec2(0,uTexel.y)).x, t=texture(tW,vUv+vec2(0,uTexel.y)).x;
  float v=s.y+(l+r+b+t-4.*s.x)*.13;
  vec2 w=uArea.xy+vUv*uArea.zw;
  for(int i=0;i<uN;i++){ vec2 q=(w-uSrc[i].xy)/uSrc[i].z; float d=dot(q,q); v+=uSrc[i].w*(1.-d)*exp(-d); }
  vec2 e=smoothstep(vec2(0),vec2(.12),vUv)*smoothstep(vec2(0),vec2(.12),1.-vUv);
  v*=mix(.93,uDamp,e.x*e.y);
  o=vec4(clamp((s.x+v)*.9995,-.2,.2),v,0,1);
}`;

  const FLUID = HEAD + `in vec2 vUv; out vec4 o; uniform vec2 uTexel; uniform float uAspect; uniform float uDt;\n`;
  S.fAdvect = FLUID + `
uniform sampler2D tV; uniform sampler2D tS; uniform float uFade; uniform vec4 uSrc[10]; uniform vec4 uPush[10]; uniform int uN; uniform float uWater; uniform int uDye;
uniform float uTime;
void main(){
  vec2 v=texture(tV,vUv).xy; vec2 p=vUv-uDt*v/vec2(uAspect,1.);
  vec4 s=texture(tS,p)*uFade;
  for(int i=0;i<uN;i++){
    vec2 q=(vUv-uSrc[i].xy)*vec2(uAspect,1.)/uSrc[i].z; float g=exp(-dot(q,q));
    if(uDye==1) s.xy+=g*vec2(uSrc[i].w,uPush[i].z)*uDt; else s.xy+=g*uPush[i].xy*uDt;
  }
  if(uDye==1){ s.x*=mix(1.,.9,smoothstep(.0,-.02,vUv.y-uWater)); s=min(s,3.); s.x*=mix(.93,1.,smoothstep(0.,.07,vUv.x)*smoothstep(0.,.07,1.-vUv.x)*smoothstep(0.,.05,1.-vUv.y)); }
  o=s;
}`;
  S.fForce = FLUID + `
uniform sampler2D tV; uniform sampler2D tDye; uniform float uTime; uniform float uSwirl; uniform float uLift;
float curl(vec2 u){ float l=texture(tV,u-vec2(uTexel.x,0)).y,r=texture(tV,u+vec2(uTexel.x,0)).y,b=texture(tV,u-vec2(0,uTexel.y)).x,t=texture(tV,u+vec2(0,uTexel.y)).x; return r-l-t+b; }
void main(){
  vec2 v=texture(tV,vUv).xy; float d=texture(tDye,vUv).x;
  float c=curl(vUv);
  vec2 e=vec2(abs(curl(vUv+vec2(0,uTexel.y)))-abs(curl(vUv-vec2(0,uTexel.y))), abs(curl(vUv-vec2(uTexel.x,0)))-abs(curl(vUv+vec2(uTexel.x,0))));
  e/=length(e)+1e-4;
  v+=e*c*uSwirl*uDt;
  vec2 q=vUv*vec2(uAspect,1.);
  v+=uDt*min(d,1.2)*vec2(.55*sin(q.y*11.+uTime*1.1+sin(q.x*9.-uTime*.7)*1.9)+.5*sin(q.y*27.-uTime*1.9+q.x*13.), uLift+.3*sin(q.x*31.+uTime*1.3+q.y*8.));
  v*=1.-.35*uDt;
  o=vec4(clamp(v,-1.5,1.5),0,1);
}`;
  S.fDiv = FLUID + `uniform sampler2D tV;
void main(){ float l=texture(tV,vUv-vec2(uTexel.x,0)).x,r=texture(tV,vUv+vec2(uTexel.x,0)).x,b=texture(tV,vUv-vec2(0,uTexel.y)).y,t=texture(tV,vUv+vec2(0,uTexel.y)).y; o=vec4(.5*(r-l+t-b),0,0,1); }`;
  S.fPress = FLUID + `uniform sampler2D tP; uniform sampler2D tDiv;
void main(){ float l=texture(tP,vUv-vec2(uTexel.x,0)).x,r=texture(tP,vUv+vec2(uTexel.x,0)).x,b=texture(tP,vUv-vec2(0,uTexel.y)).x,t=texture(tP,vUv+vec2(0,uTexel.y)).x; o=vec4((l+r+b+t-texture(tDiv,vUv).x)*.25,0,0,1); }`;
  S.fGrad = FLUID + `uniform sampler2D tP; uniform sampler2D tV;
void main(){ float l=texture(tP,vUv-vec2(uTexel.x,0)).x,r=texture(tP,vUv+vec2(uTexel.x,0)).x,b=texture(tP,vUv-vec2(0,uTexel.y)).x,t=texture(tP,vUv+vec2(0,uTexel.y)).x; vec2 v=texture(tV,vUv).xy-.5*vec2(r-l,t-b);
 v*=smoothstep(0.,.03,vUv.x)*smoothstep(0.,.03,1.-vUv.x); o=vec4(v,0,1); }`;

  // ---------------------------------------------------------------- kopīgais apgaismojums

  const LIGHT = `
uniform vec3 uGlowPos; uniform float uGlow; uniform float uTime; uniform float uCandle; uniform vec3 uCandleDir;
// Tumša studija ar lielām gaismas kastēm: tieši kontrasts padara metālu par metālu.
float boxl(vec3 d, vec3 c, vec3 x, vec2 s, float r){
  float z=dot(d,c); if(z<=.02) return 0.;
  vec3 y=cross(c,x); vec2 q=abs(vec2(dot(d,x),dot(d,y))/z)-s; float e=.05+r*1.3;
  vec2 k=1.-smoothstep(-e,e,q); return k.x*k.y;
}
vec3 env(vec3 d, float r){
  vec3 c=mix(vec3(.012,.018,.026),vec3(.075,.088,.105),smoothstep(-.6,.9,d.y));
  c+=vec3(1.,.985,.95)*2.5*boxl(d,vec3(-.5145,.6860,.5145),vec3(.7071,0.,.7071),vec2(.42,.2),r);
  c+=vec3(.86,.93,1.)*1.9*boxl(d,vec3(.8805,.3522,-.3170),vec3(.3387,0.,.9409),vec2(.2,.75),r);
  c+=vec3(.9,.95,1.)*1.25*boxl(d,vec3(-.9363,.1463,-.3190),vec3(-.3225,0.,.9466),vec2(.13,.95),r);
  c+=vec3(1.,.97,.93)*.85*boxl(d,vec3(.4243,.2828,.8602),vec3(.8968,0.,-.4424),vec2(.12,.6),r);
  c+=vec3(.75,.86,1.)*.55*boxl(d,vec3(.1,-.9063,.4105),vec3(.9950,.0998,0.),vec2(.7,.16),r);
  c+=vec3(.9,.95,1.)*1.0*exp(-pow((d.y-.13)/(.05+r*.5),2.))*smoothstep(.1,-.8,d.z);
  // plata, blāva priekšgaisma: bez tās pret skatītāju vērstās plaknes ir melnas kā stikls
  c+=vec3(.92,.96,1.)*smoothstep(-.35,1.,d.z)*(.11+.27*smoothstep(-.45,.8,d.y+.35*d.x))*(1.-.78*uCandle); // sveces gaismā mazāk, citādi metāls ir pienains
  if(uCandle>0.){ // sveces liesma un siltā siena aiz formas
    float a=dot(d,uCandleDir)-1.;
    c*=mix(vec3(1.),vec3(.40,.41,.44),uCandle);
    c+=uCandle*(vec3(1.,.69,.42)*(15.*exp(a*mix(420.,40.,min(r*4.,1.)))+.80*exp(a*8.)+.10*max(a+1.,0.))+vec3(1.,.50,.20)*.13*smoothstep(.15,-.8,d.z)*smoothstep(-.5,.3,d.y));
  }
  return c;
}
vec3 glowLight(vec3 p, vec3 r){
  vec3 l=uGlowPos-p; float d2=dot(l,l); float a=max(dot(r,l*inversesqrt(d2+1e-4)),0.);
  return vec3(1.,.36,.07)*uGlow*(pow(a,5.)*.55+.03)/(.06+d2*9.);
}
vec3 hot(float h){
  float e=smoothstep(.26,1.,h);
  return mix(vec3(1.,.10,.004),vec3(1.,.36,.045),e*e)*e*e*2.3;
}
`;

  // ---------------------------------------------------------------- galvenais kadrs

  const CAMERA = `
uniform vec3 uCam; uniform vec4 uView; // uView = (centrs x, augša y, platums, augstums) plaknē z=0
vec3 ray(vec2 uv){ return normalize(vec3(uView.x+(uv.x-.5)*uView.z, uView.y-(1.-uv.y)*uView.w, 0.)-uCam); }
`;
  const WATER = `
uniform sampler2D tW; uniform vec4 uArea; uniform float uCalm;
float ripple(vec2 p){
  float t=uTime*.55;
  return uCalm*(.0032*sin(p.x*3.1+p.y*5.3+t*1.7)+.0024*sin(-p.x*5.7+p.y*8.1-t*2.1)+.0015*sin(p.x*11.3+p.y*3.7+t*3.1)+.0011*sin(p.x*7.+p.y*17.-t*3.3));
}
float waterH(vec2 p){ return ripple(p)+textureLod(tW,(p-uArea.xy)/uArea.zw,0.).x; }
vec3 waterN(vec2 p){ float e=.022; return normalize(vec3(waterH(p-vec2(e,0))-waterH(p+vec2(e,0)),2.*e,waterH(p-vec2(0,e))-waterH(p+vec2(0,e)))); }
`;

  S.scene = HEAD + CAMERA + LIGHT + WATER + `
uniform sampler3D tD; uniform sampler3D tA; uniform sampler3D tNoise;
uniform vec3 uMin; uniform vec3 uSize; uniform vec3 uLo; uniform vec3 uHi; uniform float uVox; uniform float uBand; // uLo, uHi: kaste, kas cieši apņem formu
uniform mat3 uM; uniform vec3 uPos; uniform vec3 uC; // pasaule -> objekts: uM*(p-uPos)+uC
uniform float uWall; uniform vec4 uLamp; uniform vec4 uShArea; uniform sampler2D tSh; uniform float uFloor; uniform float uRad; uniform float uPix; uniform float uFluid; uniform int uSteps; uniform int uBounce; uniform int uRays; uniform int uTaps; uniform vec2 uJit; uniform float uHas; uniform float uFar;
uniform vec4 uJ[40]; uniform vec2 uJY; uniform vec2 uJB; // strūkla pa augstumiem: (x, rādiuss, kad izlijusi, cik sadalījusies); (apakša, solis); (centrs, platums)
uniform float uJetR; uniform float uTop; uniform float uBot; uniform float uShow; // uTop, uBot: strūklas gali
in vec2 vUv; out vec4 o;
#define PANE .95
vec3 toObj(vec3 p){ return uM*(p-uPos)+uC; }
vec3 dirObj(vec3 p){ return uM*p; }
vec3 dirWorld(vec3 p){ return p*uM; }

// Raksts strūklā ir piesaistīts metāla izliešanas brīdim, tāpēc tas krīt līdzi metālam.
vec4 jetAt(float y){
  float f=clamp((y-uJY.x)/uJY.y,0.,39.)+.5; int i=int(f); float u=f-float(i);
  vec3 w=vec3(.5*(1.-u)*(1.-u),.5+u*(1.-u),.5*u*u);
  return uJ[max(i-1,0)]*w.x+uJ[min(i,39)]*w.y+uJ[min(i+1,39)]*w.z;
}
float jets(vec3 p){
  vec4 j=jetAt(p.y); vec2 q=p.xz-vec2(j.x,0.); float te=j.z, a=te*3.1;
  q=vec2(cos(a)*q.x+sin(a)*q.y,-sin(a)*q.x+cos(a)*q.y)*vec2(1.18,.88);
  float fall=clamp(1.-p.y/.7,0.,1.); // jo zemāk, jo strūkla nemierīgāka: virsmas spraigums to žņaudz pilienos
  float r=j.y*(1.+.09*sin(te*31.)+.06*sin(te*57.)+.15*fall*fall*sin(te*83.));
  float w=min(j.w,1.), bead=sin(te*83.)+.2; r*=mix(1.,1.45*sqrt(max(bead,0.)),w); r-=.03*w*(1.-smoothstep(0.,.1,bead)); // atrāvusies strūkla: apaļi pilieni ar spraugām
  r-=.05*(1.-smoothstep(.0,.0065,j.y));
  float dy=max(p.y-uTop-.012,0.)+max(uBot-p.y,0.);
  return length(vec3(q,dy))*.88-r*.88;
}
float field(vec3 p){
  vec3 q=(p-uMin)/uSize; vec3 c=abs(q-.5)-.5; float ou=length(max(c,0.)*uSize);
  return ou>0. ? ou+uBand : textureLod(tD,q,0.).x;
}
float smin(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }
float map(vec3 p){
  float d=uHas>0. ? field(p) : 1e3;
  if(uJetR>0.) d=smin(d,jets(p),.035);
  return d;
}
// Tetraedra paraugi ciklā, lai kompilators kodu neiekopē sešreiz.
vec3 nrm(vec3 p, float e){
  vec3 n=vec3(0);
  for(int i=0;i<uTaps;i++){ vec3 k=.5773*(2.*vec3((((i+3)>>1)&1),((i>>1)&1),(i&1))-1.); n+=k*map(p+k*e); }
  return normalize(n+1e-7);
}
vec2 slab(vec3 ro, vec3 rd){ // kaste, un strūkla virs tās
  vec3 lo=uLo, hi=uHi;
  vec3 a=(lo-ro)/rd,b=(hi-ro)/rd; vec3 n=min(a,b),f=max(a,b);
  vec2 r=vec2(max(max(n.x,n.y),n.z),min(min(f.x,f.y),f.z)); if(uHas<=0.||r.y<r.x) r=vec2(1e5,-1.);
  if(uJetR>0.){ // vertikāls cilindrs ap strūklu
    vec2 c=vec2(uJB.x,0.); float R=uJB.y;
    vec2 q=ro.xz-c; float A=dot(rd.xz,rd.xz),B=dot(q,rd.xz),C=dot(q,q)-R*R,h=B*B-A*C;
    if(h>0.){ h=sqrt(h); r=vec2(min(r.x,(-B-h)/A),max(r.y,(-B+h)/A)); }
  }
  return vec2(max(r.x,0.),r.y);
}
// Atgriež (attālums, pārklājums); attālums < 0, ja garām.
vec2 march(vec3 ro, vec3 rd, float t0, float t1, int steps, float pix, float tOff){
  float t=t0, best=1e3, bt=-1.;
  for(int i=0;i<steps;i++){
    if(t>t1) break;
    float d=map(ro+rd*t), k=d/(pix*(t+tOff));
    if(k<.3) return vec2(t,1.);
    if(k<best){ best=k; bt=t; }
    float s=max(d*.92,uVox*.22);
    // Lauks zina attālumu tikai līdz 3 vokseļiem. Kur arī rupjākais līmenis ir tukšs, drīkst spert divreiz garāku soli; citādi soļi beidzas, pirms stars sasniedz tālākos zarus.
    if(uJetR<=0.&&d>uBand*.98){ vec3 q=(ro+rd*t-uMin)/uSize; if(textureLod(tD,q,2.).x>uBand*.998) s=uVox*5.; }
    t+=s;
  }
  if(best<1.3&&bt>0.) return vec2(bt,1.-smoothstep(.3,1.3,best));
  return vec2(-1.,0.);
}
// Graudaina garoza: tvaiks sastingstošo virsmu saplēš sīkos graudos, un katrs grauds spīd uz savu pusi. Atdod grauda slīpumu un, cik tuvu ir sprauga.
#define GRAIN .0155
vec3 h3(vec3 p){ p=fract(p*vec3(.1031,.1030,.0973)); p+=dot(p,p.yxz+33.33); return fract((p.xxy+p.yxx)*p.zyx); }
vec4 grain(vec3 p){
  p=mat3(.36,.48,-.8,-.8,.6,0.,.48,.64,.6)*p; p+=.38*sin(p.yzx*1.9)+.22*sin(p.zxy*4.3+1.); // sagriezts un izlocīts režģis, citādi graudi ir kantaini kā pikseļi
  vec3 b=floor(p-.5), tilt=vec3(0); float f1=9., f2=9.;
  for(int i=0;i<8;i++){ vec3 c=b+vec3(i&1,(i>>1)&1,i>>2), h=h3(c+211.), d=p-c-.22-.56*h; float l=dot(d,d); if(l<f1){ f2=f1; f1=l; tilt=(h.zxy-.5)*2.3+d*1.2; } else f2=min(f2,l); }
  return vec4(tilt,smoothstep(.0,.22,sqrt(f2)-sqrt(f1)));
}
struct Surf { vec3 E; vec3 F; vec3 n; vec3 r; float rough; float occ; };
Surf surf(vec3 p, vec3 rd, float t, float pix){ // p, rd objekta koordinātēs
  Surf s; vec3 iu=1./uSize, q=(p-uMin)*iu; bool inBox=uHas>0.&&all(greaterThan(q,vec3(0)))&&all(lessThan(q,vec3(1)));
  vec2 at=inBox?textureLod(tA,q,0.).xy:vec2(0.);
  float dj=uJetR>0.?jets(p):1e3, dv=inBox?field(p):1e3;
  float isJet=smoothstep(.02,-.02,dj-dv);
  vec3 n=nrm(p,isJet>.5?.006:max(uVox*1.25,pix*t*.8));
  float heat=at.x, cold=smoothstep(.26,.04,heat)*(1.-isJet), streak=0.;
  vec3 g=textureLod(tNoise,p*.8,0.).xyz-.5, g2=textureLod(tNoise,p.zxy*1.9+.37,0.).xyz-.5;
  s.occ=1.; float ao=1.;
  if(inBox){
    // rievas gar plūsmu: viena koordināta pāri plēvei, tās gradients dod virzienu
    vec2 k=vec2(uVox*1.4,0);
    vec3 gu=vec3(textureLod(tA,q+k.xyy*iu,0.).y,textureLod(tA,q+k.yxy*iu,0.).y,textureLod(tA,q+k.yyx*iu,0.).y)-at.y; gu/=k.x;
    float gl=length(gu), f=at.y*27.+g.x*6.;
    streak=sin(f)*.6+sin(f*1.83+g2.y*5.)*.4;
    n-=gu/(gl+1e-3)*(cos(f)*.6+cos(f*1.83+g2.y*5.)*.5)*min(gl*.16,.6)*smoothstep(20.,7.,gl)*mix(.1,.7,cold);
    n=normalize(n+(g*.55+g2*.3)*mix(.08,1.,cold));
  }
  float rime=0., gap=1.;
  if(inBox&&cold>0.){ // vietām irdena garoza, vietām gluds metāls
    rime=smoothstep(-.01,.07,g.z+g2.x*.55)*cold*smoothstep(.75,.35,pix*t/GRAIN);
    if(rime>0.){ vec4 k=grain(p/GRAIN); n=normalize(n+k.xyz*rime); gap=mix(1.,(.2+.8*k.w)*(.68+.42*fract(k.x*7.3)),rime); }
  }
  float nd=dot(n,rd); if(nd>-.02) n=normalize(n-rd*(nd+.04));
  float nv=max(dot(n,-rd),0.); s.n=n; s.r=reflect(rd,n); s.rough=mix(.04,.18,cold);
  if(inBox) s.rough+=min(abs(textureLod(tD,q,1.6).x-textureLod(tD,q,0.).x)/uVox*.22,.3); // asi izliekumi: platāks, mierīgāks atspīdums
  if(inBox){
    // aizsegtība no lauka mip līmeņiem: tumšie dobumi starp plēvēm
    float a=textureLod(tD,q+n*.05*iu,1.5).x/uBand, b=textureLod(tD,q+n*.11*iu,2.6).x/uBand, c=textureLod(tD,q+n*.2*iu,3.4).x/uBand;
    ao=clamp((clamp(.25+.35*a,0.,1.)*.45+clamp(b,0.,1.)*.3+clamp(c,0.,1.)*.25)*1.35,0.,1.);
    float s1=textureLod(tD,q+s.r*.09*iu,1.8).x/uBand, s2=textureLod(tD,q+s.r*.2*iu,2.8).x/uBand;
    s.occ=clamp(min(s1*1.6+.25,s2*1.3+.2),0.,1.);
  }
  // kvēle: šķidrums spīd caur dziestošu garozu
  if(isJet>0.){
    float low=1.-.25*smoothstep(.1,.8,p.y), te=jetAt(p.y).z, a=te*3.1;
    float vein=sin(te*38.+g.x*7.)*.5+sin(atan(n.z,n.x)*2.+a*1.4+g.y*3.)*.5;
    heat=mix(heat,max(heat*.8,(low*(.46+.46*vein)*smoothstep(.12,.8,nv)+low*.2)*1.12),isJet);
  }
  s.rough=mix(s.rough,.07,rime); ao*=gap;
  float crust=smoothstep(-.75,.7,streak+g.y*2.4+(heat-.45)*3.2);
  vec3 F0=vec3(.90,.885,.86);
  s.F=(F0+(1.-F0)*pow(1.-nv,5.))*mix(.14,1.,ao*ao*(3.-2.*ao))*(1.-.28*smoothstep(.3,.9,heat)*crust);
  s.E=hot(heat)*mix(crust,.35+.65*smoothstep(-.5,.9,streak+g.y*1.5),smoothstep(.7,1.,heat))*mix(.45,1.,nv);
  return s;
}
float hash(vec2 p){ return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5453); }
vec3 skyBg(vec3 rd){ float y=clamp(rd.y*2.2,0.,1.); vec3 c=mix(vec3(.0030,.0042,.0058),vec3(.0014,.0019,.0028),y); c+=vec3(.0045,.006,.008)*exp(-pow(rd.x*2.1,2.))*exp(-y*3.2); return c; }
// Siena aiz trauka: tumša, līdz to izgaismo svece; formas ēna nāk no atsevišķas tekstūras.
vec3 wallBg(vec3 o, vec3 d){
  vec3 c=skyBg(d); if(uCandle<=0.||d.z>-.02) return c;
  vec3 p=o+d*((-uWall-o.z)/d.z), l=uLamp.xyz-p; float d2=dot(l,l);
  vec2 u=(p.xy-uShArea.xy)/uShArea.zw*.5+.5, e=smoothstep(0.,.05,u)*smoothstep(0.,.05,1.-u);
  float sh=textureLod(tSh,u,0.).x*e.x*e.y;
  float n=textureLod(tNoise,vec3(p.xy*.21,.3),0.).x*.6+textureLod(tNoise,vec3(p.yx*.9,.7),0.).y*.4-.5;
  float ir=min(uLamp.w*l.z/(d2*sqrt(d2)),2.6)*(1.+n*.5);
  vec2 k=(p.xy-uShArea.xy)/uShArea.zw; float pool=.018+.982*exp(-dot(k,k)*1.05); // sveces loks tumšā istabā
  vec3 w=mix(vec3(1.,.30,.07),vec3(1.,.585,.27),sqrt(pool))*.20*ir*pool*(1.-.955*sh)+vec3(.0022,.0020,.0022);
  return mix(c,w,uCandle*smoothstep(-.02,.10,p.y));
}
// Trauka dibens: raupjš, no augšas izgaismots, ar tīklainiem gaismas atspulgiem un īstās formas ēnu.
vec3 floorBg(vec3 q){
  vec2 p=mod(q.xz*3.6+vec2(.7,2.1),6.2832)-250., i=p; float c=1.;
  for(int n=0;n<4;n++){ float t=uTime*.38*(1.-3.5/float(n+1)); i=p+vec2(cos(t-i.x)+sin(t+i.y),sin(t-i.y)+cos(t+i.x)); c+=1./length(vec2(p.x/(sin(i.x+t)*200.),p.y/(cos(i.y+t)*200.))); }
  c=1.17-pow(c*.2,1.4); c=min(pow(abs(c),11.)*1.25,1.);
  float g=textureLod(tNoise,vec3(q.xz*1.3,.4),0.).x*.55+textureLod(tNoise,vec3(q.zx*4.7,.8),0.).y*.45-.5;
  vec2 r=q.xz*vec2(.62,.8); float pool=.16+.84*exp(-dot(r,r));
  float oc=0.; if(uHas>0.) for(int k=0;k<4;k++){ // aizsegtība no paša formas lauka: ēna sakrīt ar katru kāju
    float h=k==0?.025:k==1?.08:k==2?.19:.38; vec3 u=(toObj(vec3(q.x,uFloor+h,q.z))-uMin)/uSize;
    vec3 b=smoothstep(vec3(0),vec3(.1,.001,.16),min(u,1.-u)); oc+=b.x*b.y*b.z*(1.-clamp(textureLod(tD,u,k==0?1.5:k==1?2.6:k==2?3.5:4.).x/uBand,-1.,1.))*(k==0?1.1:k==1?.8:.6);
  }
  float sh=exp(-1.5*oc); vec2 k=(q.xz-uPos.xz)/(max(uRad,.1)*.75); float far=max(uPos.y-uFloor,0.)/max(uRad,.1);
  if(uRad>0.) sh*=1.-.6*exp(-dot(k,k))*smoothstep(.6,1.1,far)*exp(-far*far*.45); // jau izcelta gabala mīkstā ēna
  vec3 f=vec3(.020,.030,.033)*pool*(1.+1.5*g)*(.55+.45*sh)*sh+vec3(.038,.063,.068)*c*uCalm*pool*sh;
  vec2 gq=q.xz-uGlowPos.xz; float gh=max(uGlowPos.y-uFloor,.10);
  return f+vec3(1.,.33,.055)*uGlow*.015*(1.+1.5*g)*(.35+.65*sh)/(dot(gq,gq)*1.6+gh*gh+.05);
}
vec3 deepBg(vec3 p){ // p uz rūts
  float d=clamp(-p.y,0.,3.); vec3 c=mix(vec3(.0022,.0050,.0068),vec3(.0007,.0012,.0019),1.-exp(-d*1.25));
  c+=vec3(.004,.009,.012)*exp(-pow((p.x-uGlowPos.x)*.95,2.))*exp(-d*1.5);
  float sh=sin(p.x*5.+p.y*1.7+uTime*.16)*sin(p.x*8.3-p.y*2.6-uTime*.11); c+=vec3(.0022,.005,.006)*max(sh,0.)*exp(-d*1.7)*uCalm;
  c*=mix(vec3(1.),vec3(.62,.42,.34),uCandle);
  c+=vec3(1.,.33,.06)*uGlow*.022*exp(-length((p-uGlowPos)*vec3(1.,1.,0.))*2.4);
  return c;
}
void main(){
  vec3 ro=uCam, rd=ray(vUv+uJit);
  float tp=(PANE-ro.z)/rd.z; vec3 pp=ro+rd*tp; float hp=waterH(pp.xz);
  bool under=pp.y<hp; float ts=1e5;
  if(!under&&rd.y<0.){ ts=-ro.y/rd.y; vec3 s=ro+rd*ts; ts-=waterH(s.xz)/-rd.y*.8; if(ts>40.||(ro+rd*ts).z<-uWall) ts=1e5; }
  bool wet=ts<1e4;
  // Viens cikls visiem stariem: 0 = no kameras, 1 = atspulgs metālā vai ūdenī.
  vec3 col=vec3(0), T=vec3(1), o0=toObj(ro), d0=dirObj(rd), dw=rd, pw=ro; float met=0., depth=uFar, tmax=ts, pix=uPix, tOff=0., rough=0., occ=1.; int from=0;
  for(int i=0;i<uRays;i++){
    vec2 b=slab(o0,d0); float t0=i==0?b.x:max(b.x,uVox*3.);
    vec2 h=vec2(-1.,0.);
    if(b.y>b.x&&!(i>0&&from==1&&uBounce==0)) h=march(o0,d0,t0,min(b.y,i==0?tmax:(from==1?.8:9.)),i==0?uSteps:(from==1?uBounce:uSteps/2),pix,tOff);
    if(from==1&&h.x>0.) h.y=floor(h.y)*smoothstep(uVox*3.,uVox*9.,h.x);
    if(h.x>0.&&h.y>0.){
      vec3 p=o0+d0*h.x; Surf s=surf(p,d0,h.x+tOff,pix);
      vec3 w=dirWorld(p-uC)+uPos, rw=dirWorld(s.r);
      vec3 at=vec3(1), fog=vec3(0);
      if(w.y<0.&&i==0){ at=exp(w.y*vec3(.42,.2,.15)); fog=vec3(.003,.008,.011)*-w.y; } // ūdens ņem siltumu un kontrastu
      if(i==0&&h.y>.5) depth=met=h.x;
      if(i==0&&h.y>=1.&&uRays>1){
        col+=T*(s.E*at+fog); T*=s.F*at; from=1; rough=s.rough; occ=s.occ; o0=p+s.n*uVox*1.6; d0=s.r; dw=rw; pw=w; tOff=h.x; pix=uPix*1.5; continue;
      }
      vec3 L=(env(rw,s.rough+(i>0?.12:0.))+glowLight(w,rw))*mix(.15,1.,s.occ);
      col+=T*h.y*((s.E+L*s.F)*at+fog); T*=1.-h.y;
      if(h.y>=1.) break;
    }
    if(from==1){ col+=T*(env(dw,rough)+glowLight(pw,dw))*mix(uBounce>0?.5:.12,1.,occ); break; }
    if(from==2){
      vec3 L=wallBg(pw,dw)+env(dw,.02)*.11*smoothstep(.0,.25,dw.y+.06)+glowLight(pw,dw)*.35;
      col+=T*L; break;
    }
    if(under){
      vec3 c=deepBg(pp);
      float tf=(uFloor-pp.y)/min(rd.y,-1e-3);
      if(rd.y<0.&&tf>0.){ // trauka dibens ar formas ēnu
        c=mix(c,floorBg(pp+rd*tf),exp(-max(tf-.9,0.)*.36));
      }
      float fe=pp.y-uFloor, fp=uPix*tp; // stikla trauka dibena mala priekšpusē
      if(fe<0.) c*=.30*exp(fe*1.4);
      c+=(vec3(.055,.075,.082)+vec3(1.,.36,.07)*uGlow*.10*exp(-pow((pp.x-uGlowPos.x)*1.6,2.)))*exp(-pow(fe/(fp*1.2+.002),2.))*(.35+.65*exp(-pp.x*pp.x*.5));
      col+=T*c; break;
    }
    if(!wet){ col+=T*wallBg(ro,rd); break; }
    // ūdens virsma no augšas
    if(h.x<=0.||h.y<=.5) depth=ts;
    vec3 s=ro+rd*ts, n=waterN(s.xz); n=normalize(mix(vec3(0,1,0),n,1./(1.+ts*.05)));
    vec3 r=reflect(rd,n); r.y=abs(r.y); float f=min(.02+.98*pow(1.-max(dot(n,-rd),0.),5.),.85);
    float far=mix(exp(-max(ts-4.2,0.)*.42),1.,uCandle*.8); // tālumā virsma izdziest tumsā
    vec3 add=deepBg(vec3(s.x,-.12,s.z))*.8*(1.-f)+vec3(.75,.84,.92)*.8*f*smoothstep(.10,.32,length(n.xz))*smoothstep(7.,3.6,ts);
    col+=T*(add*far+skyBg(vec3(rd.x,0.,rd.z))*(1.-far)); T*=f*far;
    from=2; o0=toObj(s+vec3(0.,.004,0.)); d0=dirObj(r); dw=r; pw=s; tOff=ts; pix=uPix*2.;
    if(uRays<2){ col+=T*(skyBg(r)+env(r,.02)*.11); break; }
  }
  if(under){ // ūdens mala: gaiša šķautne un tumša josla zem tās
    float px=uPix*tp, e=hp-pp.y; vec3 n=waterN(pp.xz);
    float edge=exp(-pow(e/(px*1.3+.0022),2.))*(.25+.9*smoothstep(-.02,.09,n.x+.4*n.z));
    col*=1.-.42*exp(-e/.018);
    col+=(vec3(.25,.29,.32)+vec3(1.,.36,.07)*uGlow*.4*exp(-pow((pp.x-uGlowPos.x)*2.2,2.)))*edge;
  }
  float z=clamp((depth-.5)/uFar,0.,1.); gl_FragDepth=z;
  o=vec4(max(col,0.)*uShow,met); // alfā metāla attālums, lai izlīdzināšana var sekot griešanai
}`;

  // ---------------------------------------------------------------- kausiņš
  S.ladle = HEAD + CAMERA + LIGHT + `
uniform vec4 uL; uniform vec3 uLiq; uniform float uMelt; uniform float uFire; uniform float uFar; uniform float uPix; uniform sampler3D tNoise; uniform int uSteps; // uL=(x,y,cos,sin); uLiq=(līmenis, šūpošanās, karstums)
in vec2 vUv; out vec4 o;
#define R .165
#define H .035
float smin(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }
vec3 tip(vec3 p){ p.xy-=uL.xy; return vec3(p.x,.891*p.y+.454*p.z,-.454*p.y+.891*p.z); } // pavērsts pret skatītāju
vec3 loc(vec3 p){ p=tip(p); return vec3(uL.z*p.x+uL.w*p.y,-uL.w*p.x+uL.z*p.y,p.z); }
vec2 map(vec3 w){ // (attālums, 1 = šķidrums)
  vec3 p=loc(w), q=p; float a=atan(q.z,-q.x);
  q.x+=.052*exp(-a*a*3.4)*smoothstep(-.13,.035,q.y); // snīpis
  float s=length(q), bowl=max(abs(s-R+.007)-.007,q.y-H);
  bowl=smin(bowl,length(vec2(length(q.xz)-sqrt(R*R-H*H)+.004,q.y-H))-.0095,.012);
  vec3 b=p-vec3(R-.01,.018,0.), d=vec3(.93,.37,0.); float h=clamp(dot(b,d),0.,2.2); vec3 e=b-d*h; e.z*=.62;
  float hd=(length(e)-mix(.017,.013,smoothstep(0.,.3,h)))*.8;
  float iron=smin(bowl,hd,.03);
  vec3 v=tip(w); float liq=max(s-R+.010,v.y-uLiq.x-uLiq.y*v.x-.002*sin(v.x*60.+uTime*9.)*abs(uLiq.y)*4.);
  if(uMelt<1.){ // auksti alvas gabaliņi: kūst cits pēc cita un iegrimst jau izkusušajā
    for(int i=0;i<9;i++){
      float k=float(i), a=k*2.4+.4, m=smoothstep(0.,1.,clamp(uMelt*2.1-k*.12,0.,1.)), rr=.030*sqrt(k)*1.25;
      vec3 c=vec3(cos(a)*rr,mix(-.012+.030*sin(k*5.)-rr*.15,uLiq.x-.012,smoothstep(.15,.9,uMelt)),sin(a)*rr), e=v-c;
      float t=k*1.7+m*.5; e.xz=mat2(cos(t),sin(t),-sin(t),cos(t))*e.xz; float u=.5+.4*sin(k*3.1); e.xy=mat2(cos(u),sin(u),-sin(u),cos(u))*e.xy;
      vec3 b=abs(e)-vec3(.034,.022,.028)*(1.-m); float nug=length(max(b,0.))+min(max(b.x,max(b.y,b.z)),0.)-.010*(1.-m)+.02*m*m;
      liq=smin(liq,nug,.003+.030*m);
    }
    liq=max(liq,s-R+.010);
  }
  return liq<iron?vec2(liq,1.):vec2(iron,0.);
}
void main(){
  vec3 ro=uCam, rd=ray(vUv); float t=(ro.z-.32)/-rd.z, t1=(ro.z+.42)/-rd.z, best=1e3, bt=-1.;
  for(int i=0;i<uSteps;i++){ if(t>t1) break; float d=map(ro+rd*t).x, k=d/(uPix*t); if(k<best){ best=k; bt=t; } if(k<.25) break; t+=d*.85+2e-4; }
  float cov=1.-smoothstep(.3,1.3,best); if(cov<=0.) discard;
  vec3 p=ro+rd*bt, n=vec3(0); float m=map(p).y;
  for(int i=0;i<4;i++){ vec3 k=.5773*(2.*vec3((((i+3)>>1)&1),((i>>1)&1),(i&1))-1.); n+=k*map(p+k*.0025).x; } n=normalize(n);
  vec3 q=loc(p), g=textureLod(tNoise,q*2.3,0.).xyz-.5, g2=textureLod(tNoise,q.zxy*7.,0.).xyz-.5;
  vec3 c; float inside=smoothstep(R-.004,R-.02,length(q))*step(q.y,H);
  if(m>.5){
    n=normalize(n+g*.05+vec3(.022*sin(p.x*46.+uTime*4.),0.,.022*cos(p.z*40.-uTime*3.)));
    vec3 r=reflect(rd,n); float e=.60+.16*(textureLod(tNoise,vec3(p.xz*1.3,uTime*.06),0.).x-.5)+.10*smoothstep(.10,.0,length(tip(p).xz));
    float solid=1.-smoothstep(.35,.95,uMelt);
    c=env(r,mix(.03,.20,solid))*vec3(.9,.83,.72)*.7+hot(e*uLiq.z)+vec3(1.,.13,.01)*.10*uLiq.z*solid;
  } else {
    // melns kalts dzelzs: vājš, plats atspīdums un silta mala pie metāla
    n=normalize(n+(g*.30+g2*.22)); vec3 r=reflect(rd,n); float f=pow(1.-max(dot(n,-rd),0.),5.);
    c=env(r,.30)*mix(vec3(.125,.13,.14),vec3(.6),f)*(1.-.5*inside)*(.75+.9*g2.x);
    float near=exp(-abs(q.y-H)*26.)*.5+inside*1.6+.05*smoothstep(-.05,-R,q.y);
    c+=vec3(1.,.20,.03)*.17*near*uLiq.z;
    // liesma apgaismo dibenu no apakšas
    c+=vec3(1.,.27,.035)*uFire*pow(smoothstep(.0,-R,q.y),1.6)*(.06+.62*pow(textureLod(tNoise,vec3(q.xz*2.2,uTime*.6),0.).x,2.));
  }
  gl_FragDepth=clamp((bt-.5)/uFar,0.,1.); o=vec4(c*cov,cov);
}`;

  // Liesma zem kausiņa, kamēr alva kūst.
  S.flame = HEAD + CAMERA + `
uniform vec4 uL; uniform float uFire; uniform float uTime; uniform sampler3D tNoise; in vec2 vUv; out vec4 o;
float nz(vec3 p){ return textureLod(tNoise,p,0.).x*.65+textureLod(tNoise,p*2.1+.31,0.).y*.35; }
void main(){
  vec2 p=vec2(uView.x+(vUv.x-.5)*uView.z,uView.y-(1.-vUv.y)*uView.w)-uL.xy;
  float y=(p.y+.47)/.44, x=p.x/.15; vec2 hq=(p+vec2(0.,.24))*vec2(1.5,1.1); vec3 halo=vec3(1.,.30,.055)*(.030*exp(-dot(hq,hq)*5.)+.012*exp(-dot(hq,hq)*1.1));
  if(y<0.||y>1.35||abs(x)>2.2){ o=vec4(halo*uFire,0.); return; }
  float n=nz(vec3(x*.17,y*.24-uTime*.55,uTime*.09)), n2=nz(vec3(x*.45+3.,y*.4-uTime*.95,uTime*.13));
  float bend=(n-.5)*2.6*y; float w=(.30+.95*smoothstep(.0,.75,y))*(1.-.35*smoothstep(.8,1.3,y));
  float d=abs(x+bend)/w; float top=1.-smoothstep(.42,1.12,y+(n2-.5)*1.5+d*.28);
  float body=smoothstep(1.,.15,d)*smoothstep(.0,.10,y)*top;
  float core=smoothstep(.62,.0,d)*smoothstep(.0,.05,y)*(1.-smoothstep(.12,.52,y+(n-.5)*.4));
  vec3 c=mix(vec3(1.,.16,.015),vec3(1.,.55,.16),body)*body*body*1.7*(1.-.75*core)+vec3(.07,.22,1.)*core*.85+vec3(.5,.7,1.)*core*core*.35;
  o=vec4((c+halo)*uFire,0.);
}`;

  // ---------------------------------------------------------------- ēna uz sienas
  // Katram sienas punktam viens stars no sveces caur to pašu 3D lauku, tāpēc ēna vienmēr sakrīt ar formu.
  S.shadow = HEAD + `
uniform sampler3D tD; uniform vec3 uMin; uniform vec3 uSize; uniform float uVox; uniform mat3 uM; uniform vec3 uPos; uniform vec3 uC; uniform vec4 uLamp; uniform vec4 uShArea; uniform float uWall; uniform int uSteps;
in vec2 vUv; out vec4 o;
void main(){
  vec3 p=vec3(uShArea.xy+(vUv*2.-1.)*uShArea.zw,-uWall), a=uM*(uLamp.xyz-uPos)+uC, d=normalize(uM*(p-uLamp.xyz));
  vec3 x=(uMin-a)/d, y=(uMin+uSize-a)/d, n=min(x,y), f=max(x,y); float t=max(max(n.x,n.y),n.z), t1=min(min(f.x,f.y),f.z), k=1e3;
  for(int i=0;i<uSteps;i++){ if(t>t1||k<0.) break; float v=textureLod(tD,(a+d*t-uMin)/uSize,0.).x; k=min(k,v/uVox); t+=max(v*.95,uVox*.5); }
  o=vec4(1.-smoothstep(-.1,.9,k),0,0,1);
}`;
  S.blur = HEAD + `uniform sampler2D tS; uniform vec2 uDir; in vec2 vUv; out vec4 o;
void main(){ float s=0.,w=0.; for(int i=-5;i<=5;i++){ float g=exp(-float(i*i)/9.); s+=g*textureLod(tS,vUv+uDir*float(i),0.).x; w+=g; } o=vec4(s/w,0,0,1); }`;

  // ---------------------------------------------------------------- pilieni un burbuļi

  S.dropV = HEAD + `
uniform vec3 uCam; uniform vec4 uView; uniform float uFar; uniform float uPix;
layout(location=0) in vec4 aPos; layout(location=1) in vec4 aData; // x,y,z,r ; tips, karstums, izstiepums x, izstiepums y
out vec2 vQ; flat out vec4 vPos; flat out vec4 vData; flat out float vFade;
const vec2 Q[6]=vec2[6](vec2(-1,-1),vec2(1,-1),vec2(-1,1),vec2(-1,1),vec2(1,-1),vec2(1,1));
void main(){
  vec2 c=Q[gl_VertexID]; vec3 p=aPos.xyz; float t=distance(p,uCam);
  float r=aPos.w, m=uPix*t*.9; vFade=min(1.,r/m); vFade*=vFade; r=max(r,m);
  vec2 s=aData.zw; float l=length(s); vec2 d=l>1e-4?s/l:vec2(0,1); vec2 n=vec2(-d.y,d.x);
  p.xy+=(d*c.y*(1.+l)+n*c.x/(1.+l*.4))*r*1.15;
  float k=(0.-uCam.z)/(p.z-uCam.z); vec2 w=uCam.xy+(p.xy-uCam.xy)*k;
  vec2 uv=vec2((w.x-uView.x)/uView.z+.5, 1.-(uView.y-w.y)/uView.w);
  gl_Position=vec4(uv*2.-1., clamp((t-r-.5)/uFar,0.,1.)*2.-1., 1.);
  vQ=c*1.15; vPos=vec4(aPos.xyz,r); vData=aData;
}`;
  S.dropF = HEAD + LIGHT + `
uniform vec3 uCam;
in vec2 vQ; flat in vec4 vPos; flat in vec4 vData; flat in float vFade; out vec4 o;
void main(){
  float d=length(vQ), w=fwidth(d); float a=1.-smoothstep(1.-w,1.+w*.2,d); if(a<=0.) discard;
  vec3 n=vec3(vQ,sqrt(max(0.,1.-dot(vQ,vQ)))); vec3 rd=normalize(vPos.xyz-uCam); vec3 r=reflect(rd,n);
  if(vData.x>2.5){ // dūmaka: burbuļi, kas ir par sīkiem, lai tos redzētu pa vienam
    float k=1.-min(1.,d*d), g=vData.z*40.; vec2 q=vQ*2.1+g; q+=.55*sin(q.yx*1.7+g); // plankumaina, citādi tā izskatās pēc bumbas
    k*=k*smoothstep(-.75,1.05,sin(q.x+1.3*sin(q.y))*sin(q.y*1.4+g)+.35*sin(q.x*3.1-q.y*2.3))*vData.y; vec3 l=uGlowPos-vPos.xyz;
    o=vec4((vec3(.115,.140,.155)*(.55+.45*exp(vPos.y*1.6))+vec3(1.,.36,.07)*uGlow*.030/(.10+dot(l,l)*9.))*k,k*.55);
  } else if(vData.x<.5){ // metāla piliens
    vec3 c=(env(r,.05)*mix(.35,1.,smoothstep(-1.,.4,n.y))+glowLight(vPos.xyz,r))*vec3(.9,.885,.86)+hot(vData.y)*mix(.5,1.,n.z);
    if(vPos.y<0.) c*=vec3(.8,.9,.93);
    o=vec4(c*a*vFade,a*vFade);
  } else if(vData.x<1.5){ // gaisa burbulis zem ūdens
    float f=pow(1.-n.z,2.6); vec3 c=vec3(.42,.52,.58)*f*.55+env(r,.02)*.1; c+=vec3(1.)*1.1*exp(-dot(vQ-vec2(-.38,.45),vQ-vec2(-.38,.45))*42.);
    c+=glowLight(vPos.xyz,r)*.5*f; float k=a*vFade*vData.y; o=vec4(c*k,k*(.12+.5*f));
  } else { // ūdens lāse
    float f=.05+.95*pow(1.-n.z,3.); vec3 c=env(r,.02)*f*.8+vec3(1.)*exp(-dot(vQ-vec2(-.35,.42),vQ-vec2(-.35,.42))*50.)*1.2+vec3(.02,.03,.036);
    c+=glowLight(vPos.xyz,r)*.6; o=vec4(c*a*vFade,a*vFade*.6);
  }
}`;

  // ---------------------------------------------------------------- pēcapstrāde

  // Laika izlīdzināšana: katrs kadrs nobīdīts par daļu pikseļa, vēsture turēta kaimiņu robežās.
  S.taa = HEAD + CAMERA + `
uniform vec3 uCam0; uniform vec4 uView0; uniform mat3 uM; uniform mat3 uM0; uniform vec3 uPos; uniform vec3 uPos0; uniform float uWall;
uniform sampler2D tS; uniform sampler2D tH; uniform vec2 uTexel; uniform float uMix; uniform vec2 uJit; in vec2 vUv; out vec4 o;
vec3 c(vec3 x){ return x/(1.+max(x.r,max(x.g,x.b))); }
vec3 u(vec3 x){ return x/max(1.-max(x.r,max(x.g,x.b)),1e-3); }
void main(){
  vec3 m=vec3(0), q=vec3(0), a=vec3(0); ivec2 p=ivec2(gl_FragCoord.xy), e=textureSize(tS,0)-1;
  for(int j=-1;j<=1;j++) for(int i=-1;i<=1;i++){ vec3 v=c(texelFetch(tS,clamp(p+ivec2(i,j),ivec2(0),e),0).rgb); m+=v; q+=v*v; if(i==0&&j==0) a=v; }
  m/=9.; vec3 d=sqrt(max(q/9.-m*m,0.))*1.3+.0015;
  vec2 uv=vUv; float t=texelFetch(tS,p,0).a;
  for(int j=-1;j<=1;j+=2) for(int i=-1;i<=1;i+=2){ float k=texelFetch(tS,clamp(p+ivec2(i,j),ivec2(0),e),0).a; if(k>0.&&(t<=0.||k<t)) t=k; }
  // kur šis punkts bija iepriekšējā kadrā: metāls kustas līdzi ķermenim, fons tikai kamerai
  vec3 rd=ray(vUv), w;
  if(t>0.) w=(uM*(uCam+rd*t-uPos))*uM0+uPos0;
  else { float up=uCam.y+rd.y*((.95-uCam.z)/rd.z); w=uCam+rd*(((up>0.?-uWall:0.)-uCam.z)/rd.z); }
  vec3 q0=uCam0+(w-uCam0)*(uCam0.z/(uCam0.z-w.z)); uv=vec2((q0.x-uView0.x)/uView0.z+.5,1.-(uView0.y-q0.y)/uView0.w);
  vec3 h=c(textureLod(tH,uv,0.).rgb); h=clamp(h,m-d,m+d);
  o=vec4(u(mix(h,a,uMix)),1.);
}`;
  S.down = HEAD + `uniform sampler2D tS; uniform vec2 uTexel; uniform float uCut; in vec2 vUv; out vec4 o;
vec3 f(vec2 d){ vec3 c=texture(tS,vUv+d*uTexel).rgb; if(uCut>0.){ float l=max(c.r,max(c.g,c.b)); c*=smoothstep(uCut,uCut*2.6,l)/(1.+l*.12); } return c; }
void main(){ o=vec4((f(vec2(-1,-1))+f(vec2(1,-1))+f(vec2(-1,1))+f(vec2(1,1)))*.25,1.); }`;
  S.up = HEAD + `uniform sampler2D tS; uniform vec2 uTexel; uniform float uGain; in vec2 vUv; out vec4 o;
void main(){ vec3 c=texture(tS,vUv).rgb*4.; vec2 e=uTexel;
 c+=(texture(tS,vUv+vec2(e.x,0)).rgb+texture(tS,vUv-vec2(e.x,0)).rgb+texture(tS,vUv+vec2(0,e.y)).rgb+texture(tS,vUv-vec2(0,e.y)).rgb)*2.;
 c+=texture(tS,vUv+e).rgb+texture(tS,vUv-e).rgb+texture(tS,vUv+vec2(e.x,-e.y)).rgb+texture(tS,vUv+vec2(-e.x,e.y)).rgb; o=vec4(c/16.*uGain,1.); }`;

  S.post = HEAD + `
uniform sampler2D tS; uniform sampler2D tB; uniform sampler2D tDye; uniform sampler3D tNoise; uniform vec2 uDyeTexel; uniform float uAspect; uniform float uTime; uniform vec3 uGlowUv; uniform float uSharp; uniform vec2 uTexel; uniform float uSmoke;
in vec2 vUv; out vec4 o;
float hash(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
vec3 tone(vec3 x){ return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.); }
void main(){
  vec3 c=texture(tS,vUv).rgb;
  if(uSharp>0.){ vec3 b=(texture(tS,vUv+vec2(uTexel.x,0)).rgb+texture(tS,vUv-vec2(uTexel.x,0)).rgb+texture(tS,vUv+vec2(0,uTexel.y)).rgb+texture(tS,vUv-vec2(0,uTexel.y)).rgb)*.25; vec3 s=c+(c-b)*uSharp; c=clamp(s,min(c,b)*.7,max(c,b)*1.35+.002); }
  c+=texture(tB,vUv).rgb*.4;
  // tvaiks: blīvums ar maigu sānu gaismu
  // mākonis, nevis dūmu diegi: platāks paraugs, ko saplēš augšup slīdošs troksnis
  vec2 k=uDyeTexel; float d=0.;
  if(uSmoke>0.){
    vec2 w=vUv*vec2(uAspect,1.)*3.2; vec3 n1=textureLod(tNoise,vec3(w.x,w.y-uTime*.16,uTime*.05),0.).xyz-.5, n2=textureLod(tNoise,vec3(w*2.7-vec2(0.,uTime*.5),uTime*.11),0.).xyz-.5;
    vec2 u=vUv+(n1.xy*.030+n2.xy*.012)/vec2(uAspect,1.);
    for(int i=0;i<6;i++){ float a=float(i)*2.4+.5, r=1.6*sqrt(float(i)+.3); d+=texture(tDye,u+vec2(cos(a),sin(a))*k*r).x; }
    d*=uSmoke/6.; d*=clamp(.95+1.5*n1.z+1.1*n2.z,.15,1.8);
  }
  float dx=texture(tDye,vUv+vec2(k.x*2.,0)).x-texture(tDye,vUv-vec2(k.x*2.,0)).x, dy=texture(tDye,vUv+vec2(0,k.y*2.)).x-texture(tDye,vUv-vec2(0,k.y*2.)).x;
  float a=1.-exp(-d*1.25); float li=clamp(.62+(dx*.9-dy*1.1)*1.6,.2,1.5);
  vec2 g=(vUv-uGlowUv.xy)*vec2(uAspect,1.);
  vec3 sm=vec3(.235,.250,.265)*li+vec3(1.,.34,.07)*uGlowUv.z*.26*exp(-dot(g,g)*60.);
  c=mix(c,sm,a*.5);
  vec2 v=(vUv-.5)*vec2(min(uAspect,1.4),1.); c*=1.-.45*smoothstep(.35,1.05,length(v));
  // kvēle paliek oranža, nevis izbalo dzeltenā
  c*=1.12; float mx=max(c.r,max(c.g,c.b))+1e-5; c=mix(tone(c),c/mx*tone(vec3(mx)).r,.4); c=pow(c,vec3(1./2.2));
  c+=(hash(gl_FragCoord.xy+fract(uTime)*91.)-.5)/160.;
  o=vec4(c,1.);
}`;
})();
