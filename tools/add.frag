 }else if(mode==17 || mode==18){ // Gothic arch / oval mirror
    vec2 center=mix(focusA,vec2(.5),sm(.14,.82,t));
    vec2 uv=(UV-center)*stretch;
    vec2 shift=uv;
    float w=mix(.009,1.26,pow(t,1.34));
    shift.y+=.052;
    float d=(mode==18?length(shift*vec2(1.,.77)):length(vec2(abs(shift.x),min(shift.y+.01,.0)*.71)))-w;
    alpha=sm(.009,-.012,d);
    float zoom=sm(.05,.84,t);
    u=focusA+uv*exp(-zoom*1.28)/stretch;
    v=focusB+(UV-center)*(.56+.44*t)+(vec2(.5)-focusB)*t;
    da=q*e*.059;db=da*.56;
    glow=brass*(line(d+.014,.003)*.7+edge(d)+line(d-.027,.0014)*.83);
    paint=vec3(.145,.032,.064)+brass*.48*pow(abs(cos(213.*d)),9.);
    opacity=sm(.028,.023,abs(d-.002))*kick;
 }else if(mode==19){ // spiral around cabinet edge
    float w=UV.x-1.72*t+.36-.032*q.y;
    alpha=sm(.043,-.043,w);
    u.x-=t*t*.36;v.x+=(1.-t)*(1.-t)*.39;
    da.x=.105*e;db.x=.162*e;
    paint=vec3(.054,.021,.055)+vec3(.155,.042,.037)*(.5+.5*cos(w*53.));
    paint+=brass*(line(abs(w)-.067,.002)*.73+line(abs(w)-.047,.001)*.51+line(w-.01,.006)*.15);
    opacity=sm(.086,.069,abs(w));glow=brass*bump(w-.087,.017)*.29;
 }else if(mode==20||mode==21){ // copper rim of a framed photograph, in & out
    float z=mode==20?1.-t:t;
    vec2 pos=mix(mode==20?focusB:focusA,vec2(.5),z);
    vec2 l=rot((UV-pos)*stretch,(.077-.077*z));
    float w=.077+.97*pow(z,1.85);
    float d=bevelBox(l,w*vec2(1.,.585),.0025);
    vec2 photo=.5+l/(2.*w*vec2(1.,.585));
    float mask=sm(.005,-.004,d)*sm(.07,.36,z);
    vec2 raw=pos+(UV-pos)*exp(-1.8*z*z);
    if(mode==20){alpha=1.-mask;u=photo;v=raw;}else{alpha=mask;v=photo;u=raw;}
    paint=mix(vec3(.26,.075,.047),brass,.79*abs(cos(d*193.)));
    opacity=sm(.049,.043,abs(d-.009))*sm(.06,.37,z)*kick;
    glow=brass*(edge(d)*.53+line(d+.017,.003)*.44);
    da=q*e*.08;db=da;
 }else if(mode==22){ // tuner sync
    float k=h(vec2(floor(UV.y*32.),floor(t*18.)));
    float f1=h(vec2(floor(UV.y*89.),floor(t*26.)));
    float disp=(k-.5)*.12*e+step(.81,k)*(.3-f1)*.31*e;
    u.x+=disp;v.x-=disp;
    alpha=sm(.4,.53,t+.296*(k-.5));da.x=.015*e;db.x=.021*e;
    glow=ice*step(.918,f1)*.27+vec3(.6,.041,.164)*bump(q.y+.59-t,.06)*.58;
 }else if(mode==23){ // eyelid, upper and lower lid move at different speeds
    float y=UV.y-.506-.24*pow(abs(UV.x-.5),2.);
    float gap=.79*(1.-e);float d=abs(y)-gap;
    alpha=sm(.43,.57,t);
    opacity=sm(-.083,.0,d);
    paint=vec3(.022,.009,.036);
    u=f+q*(1.-.14*e)/stretch;v=f+q*(1.-.245*e)/stretch;
    glow=vec3(.37,.051,.134)*edge(d)*.36;
 }else if(mode==24){ // diagonal split and countertranslation
    float d=UV.x+.236*(UV.y-.5)-mix(-.24,1.24,t);
    alpha=sm(.001,-.003,d);u.x+=t*.18;v.x-=(1.-t)*.134;
    da.y=.062*e;db.y=-da.y;
    glow=ice*line(d,.003)+brass*(line(d+.017,.001)+edge(d));
 }else if(mode==25){ // ink diffusion
    float x=nz(q*5.6)*.57+nz(q*16.)*.27+nz(q*59.)*.118+nz(q*118.)*.042;
    float d=r*.47+.72*x-t*1.36+.017;
    alpha=sm(-.018,-.16,d);
    opacity=sm(.185,.019,abs(d+.02));
    paint=vec3(.105,.012,.069)*(.94+.59*x);glow=vec3(.4,.031,.091)*edge(d-.08);
    u=f+q/stretch*(1.-.163*e);v=UV;
 }else if(mode==26 || mode==27){ // slashes and crossed chains
    vec2 p=(UV-.5)*stretch;
    float a=dot(p,vec2(.491,-.89));
    float b=dot(p,vec2(.493,.89));
    float dist=mode==27?min(abs(a),abs(b)):min(abs(a),abs(a-.163));
    float d=dist+.048-.965*t*t;
    alpha=sm(.021,-.021,d);u+=.081*sign(a)*vec2(.1,-1.)*e;
    v=(UV-.5)*(.811+.189*t)+.5;
    da=vec2(.105,.044)*e;db=q*.087*e;
    float l=sm(.02,.001,dist);
    glow=(mode==27?brass:vec3(1.,.06,.156))*(edge(d)+.68*l+.17*edge(d-.057));
 }else if(mode==28){ // crest of a turned leaf
    float x=UV.x-1.56*(1.-t)+.28+.175*q.y;
    float z=fract(x*128.);
    alpha=sm(-.017,.0,x);
    float sheet=sm(-.245,-.22,x)*sm(.03,.0,x);
    float k=clamp(-x/.23,0.,1.);
    float sh=sm(-.32,-.14,x)*sm(-.146,-.094,x);
    paint=vec3(.985,.829,.787)*(.31+.66*pow(k,.336));
    paint+=brass*line(x+.025,.0026)*.43;
    opacity=sheet*.98;
    u.x+=.06*t*e;v.y+=.077*(1.-t)*e;db.y=.04*e;
 }else if(mode==29){ // fan roses
    float petals=5.+2.*floor(t+.6);
    float w=.09*cos(5.*a-t*2.1)+.024*cos(a*12.+t*3.);
    float d=r+w-1.44*t+.16;
    alpha=sm(.052,-.017,d);glow=vec3(.93,.335,.44)*(edge(d)+.66*edge(d+.054));
    u=focusA+rot(q,-.4*t*t)*exp(-.76*t)/stretch;
    v=focusB+rot(q,.4*(1.-t)*(1.-t))*exp(-.895*(1.-t))/stretch;
    da=rot(q,1.57)*.1*e;db=da;
 }else if(mode==30){
    float blade=fract((a/TAU-.55*t)*8.);
    float d=(.94*t-.44)+(blade-.5)*.4;
    alpha=sm(-.08,.08,d);opacity=sm(.34,.09,abs(d));
    paint=vec3(.038,.013,.042)+vec3(.14,.044,.071)*blade;
    glow=brass*(line(blade-.035,.004)*.58+edge(d-.197)*.52);
    u=f+rot(q,-.28*t)*exp(-.86*t)/stretch;v=f+rot(q,.48*(1.-t))*exp(-.956*(1.-t))/stretch;
    da=rot(q,1.57)*.064*e;db=-da;

