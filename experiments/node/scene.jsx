import React from 'react';
import {AbsoluteFill, Audio, Composition, Img, interpolate, registerRoot, staticFile, useCurrentFrame} from 'remotion';

function Scene({layers = [], cues = [], audio = false, diagram = false}) {
  const frame = useCurrentFrame();
  return <AbsoluteFill style={{backgroundColor: '#faf8ff', color: '#282039', fontFamily: 'Arial'}}>
    {diagram && <Img src={staticFile('diagram.svg')} style={{position:'absolute', width:310, height:170, left:315, top:90, objectFit:'contain'}}/>}
    <svg width="100%" height="100%" viewBox="0 0 640 360">
      {layers.filter(l => frame >= l.start && frame < l.end).map((l, i) => {
        const t = Math.min(1, (frame-l.start) / Math.max(1, l.end-l.start-1));
        const x = interpolate(t, [0, 1], [l.x, l.toX ?? l.x]);
        const y = interpolate(t, [0, 1], [l.y, l.toY ?? l.y]);
        const opacity = l.fade ? Math.min(1, (frame-l.start+1)/4, (l.end-frame)/4) : 1;
        const points = l.kind === 'graph' ? l.points.map((p, n) => {
          const q = (l.toPoints ?? l.points)[n];
          return interpolate(t, [0, 1], [p[0], q[0]]) + ',' + interpolate(t, [0, 1], [p[1], q[1]]);
        }).join(' ') : '';
        return <g key={i} transform={'translate(' + x + ' ' + y + ')'} opacity={opacity}>
          {l.kind === 'box' && <rect x="-42" y="-20" width="84" height="40" rx="8" fill={l.highlight ? '#d7c5ff' : '#eee7ff'} stroke="#6948c5"/>}
          {l.kind === 'signal' && <circle r="9" fill={l.highlight ? '#6938dd' : '#aaa'}/>}
          {l.kind === 'graph' && <polyline points={points} fill="none" stroke="#6948c5" strokeWidth="3"/>}
          {l.kind !== 'signal' && l.kind !== 'graph' && <text textAnchor="middle" dominantBaseline="middle"
            fontFamily={l.kind === 'code' ? 'monospace' : 'Arial'}
            fontSize={['text', 'formula'].includes(l.kind) ? 18 : 13} fill="#282039">{l.text}</text>}
        </g>;
      })}
    </svg>
    {cues.filter(c => frame >= c.start && frame < c.end).map((c, i) =>
      <div key={i} style={{position:'absolute', bottom: 8, left: 16, right: 16, background:'#fff', textAlign:'center', fontSize:18}}>{c.text}</div>)}
    {audio && <Audio src={staticFile('narration.wav')}/>}
  </AbsoluteFill>;
}

const Root = () => <Composition id="Experiment" component={Scene} width={640} height={360}
  fps={24} durationInFrames={24} defaultProps={{layers: [], cues: [], audio: false}}
  calculateMetadata={({props}) => ({fps: props.fps, durationInFrames: props.frames})}/>;
registerRoot(Root);
