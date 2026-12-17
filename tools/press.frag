#version 430 core
in vec2 UV;
out vec4 frag;
uniform sampler2D raw,ghost;
uniform float mural;
uniform float t, beat, u, bass, energy, zoom, ink;
uniform int style, fx;
uniform vec2 focus;
const vec2 aspect = vec2(1.7777778,1.);
const vec3 lilac = vec3(.48,.65,1.), ruby=vec3(1.,.055,.157), amber=vec3(1.,.691,.423);
const float PI=3.14159265;
float ease(float a,float b,float x){return smoothstep(0.,1.,clamp((x-a)/(b-a),0.,1.));}
float hash(vec2 q){vec3 v=fract(q.xyx*vec3(.1031,.11369,.13787));v+=dot(v,v.yzx+19.19);return fract((v.x+v.y)*v.z);}
float lum(vec3 c){return dot(c,vec3(.266,.587,.147));}
float rule(float s,float w){return ease(w+.0014,w-.001,abs(s));}
float bloom(float d,float k){return exp(-abs(d)*k);}
vec2 rotate(vec2 q,float a){return vec2(q.x*cos(a)-q.y*sin(a),q.y*cos(a)+q.x*sin(a));}
vec3 tex(vec2 p){return texture(raw,clamp(p,.001,.999)).bgr;}
float rain(vec2 p,float d,float w){
 p.x+=.18*p.y;p*=vec2(63.,6.8)*d;
 p.y+=-t*(4.7*d)+hash(vec2(floor(p.x),1.))*51.;
 float f=hash(floor(p));vec2 g=fract(p)-.5;
 return step(.72,f)*max(0.,1.-abs(g.x)*w)*max(0.,1.-abs(g.y)*2.63);
}
float dust(vec2 p,float size,float phase){
 p*=size;p+=vec2(.51*sin(.57*t+phase+p.y*.3),.72*t+.48*phase);
 float h=hash(floor(p));vec2 d=fract(p)-.5+.38*sin(359.*h+vec2(.05,.72));
 return step(.71,h)*ease(.06,.011,length(d))*(.55+.45*sin(t*2.+21.*h));
}
vec3 cel(vec3 c,float n){
 float v=lum(c);float x=v*n;
 float k=(floor(x)+smoothstep(.375,.625,fract(x)))/n;
 return max(vec3(.0),c*clamp((k+.036)/(v+.036),.70,1.46));
}
void main(){
 vec2 l=(UV-.5)*aspect;
 float clock=t;if(fx==1&&t>221.) clock=t-225.36;
 float z=zoom+.009*bass+.0035*beat+.011*ease(.0,.94,u);
 float a=(.0032*sin(clock*1.231)+.005*sin(3.14159*u));
 if(fx==13||fx==14||fx==17||fx==18||fx==29){a+=.033*sin(PI*u*2.)+.021*beat;z+=.064+.043*beat;}
 if(fx==27){a=0.;z=1.;}
 vec2 q=.5+rotate(l,a)/aspect/z+(focus-.5)*(1.-1./z);
 if(fx==5||fx==26||fx==10){q=.5+rotate(l,a+.066*u)/aspect/(z+.1)+vec2(.021*(1.-u),.016*u);}
 if(fx==4||fx==3||fx==11)q.x+=.008*sin(PI*u);
 bool monitor=fx==7||fx==8||fx==9||fx==10||fx==28;
 float fragm=0.;
 if(monitor){
    float glitch=hash(vec2(floor(UV.y*59.),floor(t*11.)));
    q.x+=l.y*(.052-.096*u);q*=.958;q+=.021;
    q.x+=.001*sin(t*38.+UV.y*45.)+step(.96,glitch)*.013*beat;
    if(fx==9||fx==10){
       float cr=atan(l.y,l.x);
       float k=fract(1.91*cr+.76);
       fragm=(1.-ease(.001,.01,min(k,1.-k)))*ease(.13,.91,u)*ease(.031,.24,length(l));
       q+=sign(l)*vec2(.024,-.022)*hash(vec2(floor(1.91*cr+.76),0.))*ease(.28,.73,u);
    }
    q=(q-.5)*(1.+.049*dot(l,l))+.5;
    if(fx==7)q=vec2(.183,.04)+q*vec2(.622,.612);
    else q=vec2(.09,.11)+q*vec2(.866,.84);
 }
 vec3 c=tex(q);float y=lum(c);vec2 d=1./textureSize(raw,0);
 // sample a diagonal laplacian on the lit side of a crease
 vec3 b=tex(q+d),b2=tex(q-d),b3=tex(q+vec2(d.x,-d.y)),b4=tex(q+vec2(-d.x,d.y));
 float edge=max(0.,lum(4.*c-b-b2-b3-b4));
 float grad=length(vec2(lum(b)-lum(b2),lum(b3)-lum(b4)));
 float contour=clamp(ease(.06,.47,edge)*.91+ease(.12,.59,grad)*.33,0.,1.);
 float ramp=dot(l,vec2(.94,.37))+.12*sin(.81*t);
 float r=length(l);float g=hash(floor(gl_FragCoord.xy/2.));
 vec2 xy0=UV*vec2(1920.,1080.);
 if(ink>.50){
  c=colourplate(c,q,d,ink,xy0);
 }else{
 // Preserve the painted light and two-tone shadow boundaries from the character shader.
 vec3 classic=(b+b2+b3+b4)*.25;
 float diff=distance(c,classic);
 c=mix(c,classic,.415*(1.-ease(.025,.084,diff)));
 c=mix(c,vec3(.034,.010,.058),contour*ink*.42);
 }
 vec3 paper=vec3(.023,.012,.045);
 c=clamp((c-.022)*1.052+paper*.70,0.,1.);
 float dark=1.-ease(.03,.65,y);
 c+=vec3(.005,.019,.049)*dark;
 if(style==0||style==1){
    c=mix(c,c*vec3(1.095,.98,.897)+vec3(.041,.008,.002),.60);
    if(style==1)c+=amber*.049*ease(.31,.78,y);
 }else if(style==2||style==3){
    float k=style==3?.62:.34;
    c=mix(c,vec3(.014,.027,.09)+vec3(.658,.868,1.116)*y,k*.92);
    c+=lilac*.078*bloom(ramp-.53,5.);
 }else if(style==4){
    c=mix(c,lilac*y,.117);c+=vec3(.011,.034,.069);
 }else if(style==5||style==6){
    vec3 red=mix(vec3(.014,.016,.056),vec3(.88,.066,.185),ease(.043,.46,y));
    red=mix(red,vec3(1.,.797,.682),ease(.386,.899,y));
    c=mix(c,red,style==6?.689:.401);c+=ruby*.05*energy;
 }else if(style==7){
    c=mix(c,vec3(1.,.924,.818)*y,.38);c*=vec3(.97,.928,.98);
 }else if(style==8){c*=.29;}
 if(fx==1||fx==12||fx==15||fx==16){
    float mitt=smoothstep(.33,.71,y);
    c=mix(c,vec3(.970,.936,1.)*y+.045,mitt*.95);
 }
 if(fx==1){
    c*=vec3(.93,.922,1.032);c+=vec3(.091,.021,.026)*bloom(l.y-.20,3.);
    float x=abs(UV.x-.5);float j=abs(UV.y-.5);
    float p=rule(x-.464,.0005)*step(j,.439)+rule(j-.44,.0008)*step(x,.465);
    p+=rule(abs(x-.453)+abs(j-.42)-.022,.0015)*step(.371,j);
    p+=rule(l.y-.249,.00085)*ease(.01,.042,abs(l.x))*ease(.562,.47,abs(l.x));
    c+=amber*.72*p;
 }
 if(fx==2||fx==22||fx==11||fx==24){
    float m=ease(.22,.88,r);float g1=.158*rain(l,1.31,8.)+.238*rain(l,.67,15.);
    c+=lilac*g1*(.10+.75*m);
    c+=lilac*.037*bloom(ramp-.588+.25*sin(t*.63),3.);
 }
 if(fx==3||fx==4||fx==23||fx==5){
    vec3 light=fx==23?lilac:amber;
    float pole=ramp-.64+u*1.57;
    float sun=ease(.075,.089,abs(pole))*ease(.324,.314,abs(pole));
    c=mix(c*.963,c+light*.108*(.25+y),sun);
    c+=light*(.43*dust(l,11.,4.)+.182*dust(l,7.,3.))*ease(.2,.83,r);
 }
 if(fx==5||fx==26){
    float x=ramp+1.23-2.46*u;
    c+=amber*(.32*rule(x,.014)+.072*rule(x-.036,.004))*ease(.14,.41,y);
 }
 if(fx==26||fx==6){
    vec2 b=(UV-focus)*aspect;
    float a=atan(b.y,b.x)/6.283185+r*.006;
    float w=length(b);
    float rr=.207+.32*u;
    float q=abs(fract(a*60.-u)-.5);
    float p=(rule(w-rr,.001)+rule(w-rr-.017,.0008))*.52+rule(q,.05)*ease(.031,.015,abs(w-rr+.01));
    c+=amber*.55*p*ease(0.,.27,u)*ease(1.,.79,u);
    if(fx==6){
     float label=ease(.30,.19,abs(UV.x-.5))*ease(.129,.087,abs(UV.y-.762));
     c*=1.-label*.477;
    }
    if(fx==26)c+=ruby*.068*bloom(w-.38*fract(u*2.),67.);
 }
 if(fx==11||fx==20||fx==24){
    float glow=ease(-.67,.77,l.x+u*.35);
    c+=lilac*glow*(.055+.057*bass)*(.33+y);
    c*=1.-.139*(1.-glow);
 }
 if(monitor){
    c*=.867+.134*cos(gl_FragCoord.y*2.096);
    c+=lilac*(.12*bloom(UV.y-fract(t*.33),18.)+.027*g);
    c+=vec3(1.,.39,.501)*fragm;
    if(fx==10)c*=1.-.96*ease(.42,.93,u);
    if(fx==28)c+=.078*ruby;
    float h1=ease(.145,.011,abs(UV.y-.849));
    if(fx==7)c=mix(c,vec3(.012,.023,.082),.92*ease(.668,.727,UV.x)*ease(.658,.738,UV.y));
    c+=lilac*.53*(rule(abs(UV.x-.5)-.453,.001)*step(abs(UV.y-.5),.425)+rule(abs(UV.y-.5)-.425,.001)*step(abs(UV.x-.5),.454));
 }
 if(fx==12||fx==15||fx==16){
    float pos=fx==12?.72:.738;
    float d=abs(abs(l.x)-.388);float e=abs(UV.y-pos);
    float b=step(d,.278)*step(e,.071);
    vec3 col=fx==12&&l.x>0.?lilac:ruby;
    if(fx==15){d=abs(l.x);b=step(d,.357)*step(e,.071);col=lilac;}
    float end=fx==15?.357:.278;
    float border=rule(d-end,.001)*step(e,.071)+rule(e-.071,.0015)*step(d,end);
    vec3 glass=mix(vec3(.105,.037,.136),col,.37*ease(.31,.80,u)*step(.0,l.x)+.083);
    c=mix(c,glass,.86*b);c+=col*.94*border;
    float chosen=(fx==16?1.:step(0.,l.x))*ease(.37,.63,u)*ease(1.,.80,u);
    c+=col*(.207*b+.85*border)*chosen;
    float ringRadius=length(vec2(l.x-.388,UV.y-pos));
    if(fx!=15)c+=col*rule(ringRadius-.417*ease(.425,.914,u),.0019)*chosen;

 }
 if(fx==13||fx==14||fx==17||fx==18||fx==21||fx==29){
    float d=l.x-.36*l.y+.26*sin(t*1.65);
    float cut=abs(fract(d*2.)-.5);
    float bar=.73*ease(.404,.462,cut)+.27*ease(.242,.472,cut);
    c*=1.-bar*.61*(.44+.56*ease(.12,.65,r));c+=ruby*bloom(cut-.475,61.)*.155*beat;
    if(fx==14||fx==18||fx==29){
        float a=atan(l.y,l.x);
        float speed=.28*pow(hash(vec2(floor(a*72.),floor(t*9.))),5.);
        c+=ruby*speed*ease(.395,.98,r)*(.45+.56*beat);
    }
    c+=ruby*energy*.174*ease(.409,.92,r);
 }
 if(fx==19)c=vec3(.014,.009,.037)+ruby*.026*bloom(r,.6);
 if(fx==25)c=mix(c,ruby*lum(c),.28)*(.83-.69*ease(.43,.99,u));
 if(fx==27){
    if(ink<.45)c=mix(c,tex(q),.54);
    float snap=exp(-abs(t-110.775)*25.);
    c=mix(c,vec3(1.,.936,.879),.43*snap);
    if(t>110.75&&t<114.74){
       float paperTone=ease(.55,.73,y);
       c=mix(c,vec3(1.,.879,.816)*y, .44*paperTone);
       float edges=ease(.025,.08,y)*ease(.289,.19,y);
       c=mix(c,tex(q),.29*edges);
    }
 }
 if(fx==30||fx==17||fx==18){
   float lightline=sin(PI*u);
   c+=vec3(.065,.024,.028)*lightline*ease(.52,.83,r);
 }

 // Reflected type passes behind the silhouette. The colour separation doubles as a holdout matte.
 if(mural>0.){
   float safe=smoothstep(.142,.297,abs(l.x))*(1.-smoothstep(.217,.45,y));
   safe*=smoothstep(.016,.106,y)*smoothstep(-.062,.076,c.r-c.b+.04);
   vec2 w=rotate(l,mural==3.?-.112:.047);
   float timeG=(u-.5)*2.;
   vec2 tc=w/vec2(1.75,.584)+.5;
   float strength=.58;vec3 chroma=amber;
   if(mural==1.){
      tc.x=.52+(tc.x-.5)*(1.-.225*u)+.092*timeG;tc.y=.59+(tc.y-.5)*(1.-.13*u);
      strength=.36;chroma=vec3(1.,.48,.51);
   }else if(mural==2.){
      tc.y*=1.72;tc.y+=.431*u;tc.x+=floor(tc.y)*.083-.41*u;tc=fract(tc);
      strength=.33;chroma=vec3(.65,.747,1.);safe=smoothstep(.028,.147,y)*(1.-smoothstep(.16,.367,y))*smoothstep(.22,.69,r);
   }else if(mural==3.){
      tc.x=.5+(tc.x-.5)*(.86-.13*beat)-.09*timeG;
      tc.y=.51+(tc.y-.5)*(.856+.03*u);safe*=ease(.71,.45,UV.y);
      chroma=vec3(1.,.132,.272);strength=.615;
   }else if(mural==4.){
      tc.y*=2.7;float id=floor(tc.y);tc.x+=id*.209+(.5-mod(id,2.))*1.076*u;tc=fract(tc);
      chroma=vec3(.869,.034,.072);strength=.56;
   }else if(mural==5.){
      tc.y+=.125+.142*u;tc.x+=.16*timeG;chroma=vec3(.68,.84,1.);strength=.50;
   }
   float glyph=texture(ghost,tc).r;
   if(any(lessThan(tc,vec2(0.)))||any(greaterThan(tc,vec2(1.))))glyph=0.;
   safe*=ease(.42,.26,c.r)*ease(.23,.155,c.b);
   float factor=ease(.03,.189,u)*ease(.922,.72,u)*safe*strength;
   c+=glyph*chroma*factor;
 }

 c*=1.-.267*ease(.31,1.02,r);
 frag=vec4(clamp(c,.0,1.),1.);
}

