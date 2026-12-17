#version 430 core
// Both sources are rendered at the current time. Inputs and output are sRGB.
in vec2 UV;
out vec4 frag;
uniform sampler2D departing, arriving;
uniform vec2 focusA,focusB;
uniform float progress,aspect;
uniform int mode;
const float PI=3.14159265, TAU=6.283185307;
const vec3 brass=vec3(1.,.786,.477);
const vec3 ice=vec3(.597,.865,1.);
float sm(float a,float z,float t){return smoothstep(.0,1.,(t-a)/(z-a));}
float bump(float x,float w){return exp(-x*x/(w*w));}
float line(float x,float w){return sm(w+.0028,w-.0028,abs(x));}
vec2 rot(vec2 q,float t){return vec2(q.x*cos(t)-q.y*sin(t),q.y*cos(t)+q.x*sin(t));}
float h(vec2 p){vec3 v=fract(p.xyx*vec3(.1031,.11369,.13787));v+=dot(v,v.yzx+19.19);return fract((v.x+v.y)*v.z);}
float nz(vec2 q){
 vec2 i=floor(q);vec2 f=fract(q);f=f*f*(3.-2.*f);
 return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);
}
vec2 repeatMirror(vec2 p){return 1.-abs(mod(p,2.)-1.);}
vec3 take(sampler2D src,vec2 p){return texture(src,repeatMirror(p)).rgb;}
vec3 flow(sampler2D src,vec2 p,vec2 v){
 vec3 c=vec3(0.);
 for(int i=-4;i<=4;i++){
  float x=float(i)*.25;
  c+=take(src,p+x*v*.479)*(.6-.19*abs(x));
 }
 return c/4.45;
}
float bevelBox(vec2 p,vec2 span,float corner){
 vec2 v=abs(p)-span+corner;return min(0.,max(v.x,v.y))+length(max(v,0.))-corner;
}
float edge(float v){return .38*exp(-abs(v)*169.)+.15*exp(-abs(v)*39.);}
vec3 zinc(vec3 c,float w){return mix(vec3(dot(c,vec3(.246,.621,.133))),c,w);}
void main(){
 float t=clamp(progress,0.,1.);
 if(t<=.00001||t>=.99999){frag=vec4(t<.5?take(departing,UV):take(arriving,UV),1.);return;}
 vec2 stretch=vec2(aspect,1.);
 vec2 f=mix(focusA,focusB,t);
 vec2 q=(UV-f)*stretch;
 float r=length(q),a=atan(q.y,q.x);
 float m=length(stretch);
 float kick=sin(t*PI);float e=kick*kick;
 float alpha=t;
 vec3 glow=vec3(0.);
 vec2 u=UV,v=UV;
 vec2 da=vec2(0.),db=da;
 vec3 c=vec3(0.);
 vec3 paint=vec3(0.);
 float opacity=0.;
 if(mode==1||mode==12||mode==16){
  // Retain the clock's tangent and the direction of its rotation across the cut.
  float signv=mode==16?-1.:1.;
  float angle=(mode==1?.61:1.199)*signv;
  vec2 A=rot(q,angle*t*t);vec2 B=rot(q,-angle*(1.-t)*(1.-t));
  float depth=mode==16?-1.:1.;
  u=focusA+A*exp(-depth*t*1.19)/stretch;
  v=focusB+B*exp(depth*(1.-t)*.58)/stretch;
  float spokes=mode==12?20.:60.;
  float d=r/m-(t*.587-.024)+(mode==12?.014:.0035)*sin(a*(mode==12?12.:6.)+t*5.)*kick;
  float k=abs(fract((a/TAU-.27*t)*spokes)-.5);
  float ticks=sm(.32,.26,k);
  float band=sm(.046,.017,abs(d));
  alpha=sm(.081,-.073,d+.018*ticks);
  glow=brass*(edge(d)+.7*band*ticks+line(d-.044,.0016)*.33);
  glow+=ice*(line(d+.066,.0019)+line(d+.084,.001))*.541;
  da=(A.yx*vec2(-1.,1.)-.56*A)*.143*e;
  db=(B.yx*vec2(-1.,1.)-.56*B)*.09*e;
 }else if(mode==2||mode==15){
  // A lamp, a window and two uprights sweep through in the train's own direction.
  float dir=mode==2?1.:-1.;
  float x=dir*(UV.x-.5)+.047*(UV.y-.5)-mix(-.931,.931,t);
  alpha=sm(.045,-.045,x);
  u.x+=dir*t*t*.483;v.x-=dir*(1.-t)*(1.-t)*.408;
  da.x=.135*e;db.x=.18*e;
  vec2 l=vec2(x,UV.y-.49);
  float window=sm(.0,-.041,bevelBox(l,vec2(.229,.291),.049));
  float thick=sm(.379,.265,abs(x));
  float y=abs(l.y);
  paint=vec3(.023,.072,.076)*(.82+.34*nz(l*32.));
  paint+=brass*(line(y-.333,.006)+line(y-.351,.002)+line(y-.396,.012))*.638;
  paint+=brass*line(abs(x)-.261,.006)*.675;
  paint+=brass*window*(.61+.2*cos(l.x*32.))*(.718+.12*sin(x*115.+t*43.));
  paint*=1.-.781*sm(.032,.009,abs(l.x));
  opacity=thick*(1.-.25*window);
  glow=brass*(.243*bump(y-.289,.043)+.081)*thick;
 }else if(mode==3){
  // The highlight in one iris turns into the light on the opposing face.
  u=focusA+rot(q,.198*t)*exp(-3.53*t*t)/stretch;
  v=focusB+rot(q,-.198*(1.-t))*exp(-1.49*(1.-t)*(1.-t))/stretch;
  float boundary=r/m-.634*pow(t,2.24);
  alpha=sm(.046,-.063,boundary)*sm(.24,.478,t);
  da=q*.16*e;db=q*.106*e;
  glow+=brass*(.217*bump(q.y,.017)+.195*bump(q.x,.013)+.558*bump(r,.048));
  glow+=ice*(edge(boundary)*.541+.212*bump(r,.27));
  glow+=brass*line(boundary+.012,.0018)*.282;
 }else if(mode==4||mode==13){
  // Refracted water front. The horizon bends before the surface opens.
  float s0=mode==13?-1.:1.;
  float d=r/m-t*.763+.098;
  float phase=(d+.17)*79.+.69*sin(a*12.+t*4.);
  float w=.039*sin(phase)*bump(d,.102);
  vec2 n=q/(.00001+r);
  u=UV+(n*w-.123*q*t)*kick;
  v=UV+(n*w*.821+.077*q*(1.-t))*kick;
  if(mode==13){
   u=f+rot((u-f)*stretch,1.231*t*t)/stretch;
   v=f+rot((v-f)*stretch,-.98*(1.-t)*(1.-t))/stretch;
  }
  alpha=sm(.052,-.041,d+w*.32);
  glow=ice*(.57*edge(d)+.18*edge(d-.05)+.18*bump(d+.035,.047)*max(.0,cos(phase)));
  da=n*.029*e;db=da;
 }else if(mode==5){
  // Twelve pleated blades close along the parasol's seams, then unfold over the next shot.
  float blades=12.;
  float theta=(a/TAU+.324*t)*blades;
  float co=abs(fract(theta)-.5);
  float d=(t-.5)*2.52+(co-.25)*.401+r/m*.29;
  alpha=sm(-.066,.094,d);
  opacity=sm(.692,.36,abs(d));
  vec3 silk=mix(vec3(.243,.028,.061),vec3(.799,.132,.114),.286+co*1.357);
  paint=silk*(.74+.18*h(vec2(floor(theta),.97))+.06*nz(q*69.));
  paint+=brass*(line(co-.454,.014)*.62+line(d-.341,.013)*.51);
  paint=mix(paint,brass,sm(.026,.021,r));
  u=f+rot(q,-.968*t*t)*exp(-t*.781)/stretch;
  v=f+rot(q,.888*(1.-t)*(1.-t))*exp((1.-t)*.425)/stretch;
  da=rot(q,1.57)*.083*e;db=da;
 }else if(mode==6){
  // Layered steam from the cups drifts through the cabin glass.
  vec2 p=q*vec2(4.81,2.97)+vec2(.0,-1.23*t);
  float z=.48*nz(p)+.31*nz(p*2.81)+.21*nz(p*9.7);
  float d=UV.y-1.67*t+.364+.49*(z-.5)+.21*sin((q.x+t)*4.);
  u=UV+vec2(.053*(z-.482),-.178*t*t)*kick;
  v=UV+vec2(.044*(z-.54),.161*(1.-t)*(1.-t))*kick;
  alpha=sm(.194,-.172,d);
  glow=mix(ice,brass,z)*(.148+.337*z)*bump(d,.214);
  da=vec2(.01,.073)*e;db=da;
 }else if(mode==7||mode==8){
  float X=abs(q.x)/aspect;
  float d=X-.71*t+.101;
  if(mode==7){
   u=focusA+q*exp(-.723*t*t)/stretch;
   v=focusB+q*exp(.218*(1.-t))/stretch;
   d=-X-.688*t+.573;
   alpha=sm(.066,-.018,d);
   glow=brass*.71*edge(d);
   da=-q*.097*e;db=da;
  }else{
   // The light seen through the last inch of the sliding doors takes over the frame.
   d=X-.74*pow(sm(.392,.938,t),1.386);
   alpha=sm(.043,-.017,d)*sm(.38,.55,t);
   u=focusA+q*exp(-1.021*t*t)/stretch;
   v=focusB+rot(q,.214*(1.-t))*exp(-1.807*(1.-t)*(1.-t))/stretch;
   da=q*.079*e;db=q*.149*e;
   float bar=exp(-abs(d)*16.)*.26+exp(-abs(d)*102.)*.628;
   float rays=pow(max(0.,cos(69.*a+13.*t)),7.)*bump(t-.66,.241);
   glow=brass*(bar+.124*rays+.247*bump(t-.509,.135)*bump(q.x,.36));
   glow+=ice*.282*bump(t-.509,.098)*bump(q.y,.076);
  }
 }else if(mode==9){
  // Follow a diagonal rail as it crosses the camera.
  float x=dot(q,normalize(vec2(.71,.92)))/m;
  float d=x+.708-t*1.416+.047*sin(a*2.+t*3.);
  u=UV-.167*vec2(.745,1.)*t*t;v=UV+.142*vec2(.745,1.)*(1.-t)*(1.-t);
  alpha=sm(.087,-.114,d);
  da=vec2(.084,.091)*e;db=da;
  glow=brass*(edge(d)+.28*edge(d-.055))+.146*ice*bump(d,.061);
 }else if(mode==10){
  // Two comma-shaped fields exchange their positions around the same center.
  float p=(t-.5)*PI*1.06;
  vec2 k=rot(q,-p);
  float r0=.325*m;
  float val=k.x;
  if(k.y>=0.)val=max(val,.5*r0-length(k-vec2(.0,r0*.5)));
  else val=min(val,length(k+vec2(.0,r0*.5))-.5*r0);
  float d=val+pow(abs(t-.5)*2.,4.39)*sign(t-.5)*.849*m;
  alpha=sm(-.006,.006,d);
  float medallion=sm(.083,.34,t)*sm(.917,.66,t);
  u=mix(UV,f+(k+vec2(.144,.167))*1.37/stretch+vec2(.071,.093),medallion);
  v=mix(UV,f+(k-vec2(.144,.153))*1.412/stretch+vec2(-.044,.168),medallion);
  glow=mix(brass,ice,alpha)*(.41*edge(d)+.734*line(r-r0,.002));
  da=rot(q,1.571)*.014*e;db=da;
 }else if(mode==11||mode==14){
  // Staggered mirror facets take their phase from distance to the common origin.
  float sides=mode==11?9.:16.;
  float sector=floor((a/TAU+.5)*sides);
  float rand=h(vec2(sector,3.842));
  float q0=fract((a/TAU+.5)*sides);
  float facet=min(q0,1.-q0);
  float d=t*1.71-.157-.519*rand-r/m;
  alpha=sm(-.041,.043,d);
  float shift=.055+.103*rand;
  float ang=(rand-.5)*.745*e;
  u=focusA+rot(q,ang)*exp(-t*shift*2.5)/stretch;
  v=focusB+rot(q,-ang*.56)*exp(-(1.-t)*shift*2.)/stretch;
  da=q*e*.045;db=da;
  glow=mix(brass,ice,rand)*(.431*edge(d)+sm(.032,.0,facet)*.242+.074*bump(d,.094));
 }else alpha=t;
 vec3 left=flow(departing,u,da),right=flow(arriving,v,db);
 if(mode==10){
  vec3 a1=mix(vec3(.202,.173,.382),vec3(.94,.917,.945),dot(left,vec3(.3,.6,.1)));
  vec3 a2=mix(vec3(.858,.883,.924),vec3(.21,.148,.375),dot(right,vec3(.3,.6,.1)));
  float mask=sm(.083,.34,t)*sm(.917,.66,t);
  left=mix(left,a1,mask*.906);right=mix(right,a2,mask*.948);
  float veil=mask*sm(.325*m,.327*m,r);
  float q1=mod(floor(a*48./TAU+t*6.),2.);
  vec3 ring=vec3(.042,.039,.079)+vec3(.309,.301,.52)*q1*line(r-.344*m,.014);
  ring+=ice*line(r-.355*m,.0016)*.659;
  left=mix(left,ring,veil);right=mix(right,ring,veil);
 }
 c=mix(left,right,alpha);
 c=mix(c,paint,opacity);
 c+=glow*kick*(1.-c*.41);
 c+=.027*e*(h(gl_FragCoord.xy+floor(t*45.))-.5);
 frag=vec4(c,1.);
}

