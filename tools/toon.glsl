// Flat inks. Five three-colour separations, shared shell black and paper.
// Smooth masks strictly at ink boundaries for antialiasing; no continuous specular lobes.
float stepInk(float v,float z){return smoothstep(z-.014,z+.014,v);}
vec3 colourplate(vec3 dye,vec2 uv,vec2 px,float amount,vec2 paperXY){
 vec3 ink0=vec3(.032,.015,.081);
 vec3 n=tex(uv-vec2(0.,2.27*px.y)),s=tex(uv+vec2(0.,2.27*px.y));
 vec3 e=tex(uv+vec2(2.27*px.x,0.)),w=tex(uv-vec2(2.27*px.x,0.));
 vec3 n1=tex(uv-vec2(0.,.91*px.y)),s1=tex(uv+vec2(0.,.91*px.y));
 vec3 e1=tex(uv+vec2(.91*px.x,0.)),w1=tex(uv-vec2(.91*px.x,0.));
 vec3 base=(dye*4.+(n1+s1+w1+e1)*2.+(n+s+e+w))/16.;
 float y=lum(base);
 float val=lum(dye);
 vec3 dx=e-w,dy=s-n;
 float h=sqrt(dot(dx,dx)+dot(dy,dy))*.58;
 float fast=length(vec2(lum(n1-s1),lum(e1-w1)));
 float lap=lum(n+s+e+w)*.25-val;
 float key=max(base.r,max(base.g,base.b));
 float level=.63*y+.37*key;
 float k1=stepInk(level,.092),k2=stepInk(level,.183),k3=stepInk(level,.292),k4=stepInk(level,.456),k5=stepInk(level,.618),k6=stepInk(level,.776),k7=stepInk(level,.916);
 float pale=smoothstep(.46,.58,base.b)*step(.47,base.g);
 float cool=smoothstep(-.016,.031,base.b-base.r);
 float metal=smoothstep(.026,.086,base.g-base.b)*smoothstep(-.099,.075,base.r-base.b);
 float blush=step(.35,base.r)*smoothstep(.122,.228,base.r-base.g)*(1.-metal);
 vec3 d1=mix(vec3(.155,.055,.157),vec3(.073,.102,.227),cool);
 vec3 d2=mix(vec3(.316,.097,.206),vec3(.171,.209,.376),cool);
 vec3 d3=mix(vec3(.474,.137,.236),vec3(.268,.348,.532),cool);
 vec3 d4=mix(vec3(.699,.233,.355),vec3(.405,.533,.703),cool);
 vec3 d5=mix(vec3(.932,.431,.475),vec3(.603,.775,.882),cool);
 vec3 d6=mix(vec3(1.,.733,.609),vec3(.832,.882,.990),cool);
 d2=mix(d2,vec3(.347,.123,.130),metal);d3=mix(d3,vec3(.64,.276,.157),metal);
 d4=mix(d4,vec3(.927,.511,.239),metal);d5=mix(d5,vec3(1.,.748,.365),metal);d6=mix(d6,vec3(1.,.883,.649),metal);
 d4=mix(d4,vec3(.70,.39,.457),pale*.47);
 vec3 c=mix(ink0,d1,k1);c=mix(c,d2,k2);c=mix(c,d3,k3);c=mix(c,d4,k4);
 c=mix(c,d5,k5);c=mix(c,d6,k6);c=mix(c,mix(vec3(1.,.931,.797),vec3(.986,.952,1.),pale),k7);
 c=mix(c,vec3(1.,.907,.794),pale*(1.-cool)*k5*.53);
 // selectively pull ink to the dark side rather than making a computer contour on both edges
 float scratch=0.;
 float outline=smoothstep(.083,.216,h+lap*.81+scratch);
 outline=max(outline,smoothstep(.096,.27,fast+lap*.51));
 outline=max(outline,smoothstep(.036,.101,lap+.18*h));
 float shine=smoothstep(.116,.43,-lap)*smoothstep(.31,.73,val);
 float pop=step(.08,base.g-base.b)*smoothstep(.046,.26,-lap)*.8;
 c=mix(c,vec3(1.,.91,.681),pop);
 c=mix(c,ink0,outline*(1.-shine)*.816);
 c=mix(c,vec3(1.,.978,.871),shine);
 // Deliberately flat, edge-coloured shadow shapes. No print pattern.
 c=mix(c,vec3(.076,.033,.146),.085*(1.-k3));
 return mix(dye,c,amount);
}
