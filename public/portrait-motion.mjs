// One frontal pose for the WebGL player and the transparent video fallback.
const fps=24
const duration=8
const fixed={
 cx:633,scale:1.84,top:-83.5,
 ANGLE_X:0,ANGLE_Y:0,EYE_BALL_X:0,EYE_BALL_Y:0,
 ZB1:0,MOUTH_OPEN_Y:-9
}
const names=['nod','EYE_L_OPEN','EYE_R_OPEN','BZX','STQh','XD','BODY_ANGLE_Z','LHFX','RHFX','trail']
const frames=Array.from({length:fps*duration},(_,i)=>{
 const t=i/fps
 const phase=2*Math.PI*t/duration
 const breath=Math.sin(2*phase)
 const sway=Math.sin(phase)
 // This rig uses 0 for open eyes and 20 for closed. Close faster than reopening.
 const blink=at=>Math.max(0,1-Math.abs(t-at)/(t<at ? .09 : .15))
 const eyes=20*Math.max(blink(2),blink(5.75))
 const hair=.85*Math.sin(phase-.26)+.28*Math.sin(2*phase-.48)
 return [0,eyes,eyes,.62*sway,1.3*breath,1.4+.82*breath,.21*sway,hair,hair,.18*hair]
})

export const portraitOptions={view:'portrait',book:false,requireModel:true,clip:{fps,fixed,names,frames}}
