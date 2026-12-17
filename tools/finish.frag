#version 430
in vec2 UV;
uniform sampler2D plate;
uniform float t,hit,bass,drama;
uniform int format;
out vec4 frag;
float rng(vec2 p){vec3 p3=fract(vec3(p.xyx)*.1031);p3+=dot(p3,p3.yzx+33.33);return fract((p3.x+p3.y)*p3.z);}
vec3 plate_rgb(vec2 p){
 float r=length((p-.5)*vec2(1.566,1.));
 vec2 l=(p-.5);
 vec2 pos=p;
 vec3 c=texture(plate,pos).rgb;
 vec2 sz=1./vec2(1920.,1080.);
 // Subpixel anti-alias on diagonal outlines and a small optical diffusion just on exposed lights.
 vec3 up=texture(plate,pos+sz*vec2(-.75,.75)).rgb,down=texture(plate,pos+sz*vec2(.75,-.75)).rgb;
 vec3 left=texture(plate,pos-sz*.75).rgb,right=texture(plate,pos+sz*.75).rgb;
 vec3 avg=(up+down+left+right)*.25;
 c=mix(c,avg,.19*smoothstep(.04,.23,length(c-avg)));
 vec3 spill=(texture(plate,pos+sz*vec2(4.,.0)).rgb+texture(plate,pos+sz*vec2(-4.,.0)).rgb+texture(plate,pos+sz*vec2(.0,4.)).rgb+texture(plate,pos-sz*vec2(.0,4.)).rgb)*.25;
 c+=max(spill-.59,vec3(.0))*.072;
 c+=vec3(.004,.001,.012)*drama;
 c*=1.+.019*hit+.011*bass+.001*sin(t);
 c*=1.-.14*smoothstep(.52,1.02,r);
 c+=vec3(.002,.001,.006);
 return clamp(c,.0,1.);
}
void main(){
 vec2 p=UV;
 if(format==0){frag=vec4(plate_rgb(p),1.);return;}
 // Only one download per frame. NV12 is sampled with centred chroma.
 float h=textureSize(plate,0).y;
 float w=textureSize(plate,0).x;
 float y=gl_FragCoord.y;float x=gl_FragCoord.x;
 if(y<h){
    vec3 c=plate_rgb(vec2(x/w,y/h));
    frag=vec4((16.+219.*dot(c,vec3(.2126,.7152,.0722)))/255.);
 }else{
    float isCr=mod(floor(x),2.);
    vec2 uv=vec2((floor(x*.5)*2.+1.)/w,2.*(y-h)/h);
    vec3 c=texture(plate,uv).rgb;
    frag=vec4((128.+224.*dot(c,mix(vec3(-.114572,-.385428,.5),vec3(.5,-.454153,-.045847),isCr)))/255.);
 }
}
