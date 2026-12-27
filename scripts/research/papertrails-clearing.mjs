// Node 24; no network or installed packages. Pass a clean checkout of the pinned MIT project.
import { execFileSync } from 'node:child_process';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const root = resolve(process.argv[2] || '.');
const pin = '5a284f71164ea3bd54ee788553e21f7f21a1b7b7';
const git = (...args) => execFileSync('git', ['-C', root, ...args], {encoding:'utf8'}).trim();
if (git('rev-parse','HEAD') !== pin || git('status','--porcelain','--','src').length)
  throw Error('Expected pinned checkout without edits to src');
const url = pathToFileURL(resolve(root, 'src/world/wfc.js')).href;
const {CONFIG} = await import(pathToFileURL(resolve(root,'src/core/config.js')).href);
const original = (await import(url)).createWFC;
// Change only two clearance rules in memory. All other rules, per-cell options and seeds stay fixed.
const alt = url+'?withoutClearing';
const hook = registerHooks({load(u,ctx,next) {
  const r=next(u,ctx); if(u!==alt) return r;
  let s=String(r.source);
  for (const [from,to] of [
    ['(IS_CLEAR[t] && nTrees ? (nTrees > 1 ? 0.05 : 0.3) : 1)','1'],
    ['if (nClear + nClearDiag > 0) {','if (false) {']
  ]) { if(s.split(from).length!==2) throw Error('Unexpected source'); s=s.replace(from,to); }
  return {...r,source:s};
}});
const control=(await import(alt)).createWFC;
hook.deregister();

const group=s=>new Set(s.split(' '));
const landmarks=group('church manor market_square barn_farm windmill blossom_gazebo watchtower desert_ruin');
const tall=group('forest grove blossom_orchard deep_pines snow_pines hills');
const [ox,oz]=CONFIG.wfc.originLocal, dirs=[[-1,0,'w','e'],[1,0,'e','w'],[0,-1,'n','s'],[0,1,'s','n']];
for (const [label,create] of Object.entries({original,control})) {
  const r={landmarks:0,inner:{edges:0,tall:0},seam:{edges:0,tall:0},badSockets:0,chunks:0,fallback:0};
  const key=(x,z)=>x+','+z;
  for(let seed=1;seed<=8;seed++){
    const w=create({seed}), grid=new Map();
    for(let z=-32;z<32;z++)for(let x=-32;x<32;x++)grid.set(key(x,z),w.get(x,z));
    for(const c of grid.values()){
      const {x,z,tileId}=c;if(landmarks.has(tileId))r.landmarks++;
      for(const [dx,dz,side,back] of dirs){
        const n=grid.get(key(x+dx,z+dz));if(!n)continue;
        if(c.sockets[side]!==n.sockets[back])r.badSockets++;
        if(!landmarks.has(tileId))continue;
        const cross=((x+ox)>>3)!==((x+dx+ox)>>3)||((z+oz)>>3)!==((z+dz+oz)>>3);
        const b=cross?r.seam:r.inner;b.edges++;if(tall.has(n.tileId))b.tall++;
      }
    }
    r.chunks+=w.stats.chunks;r.fallback+=w.stats.fallbackChunks;
  }
  console.log(label,JSON.stringify(r));
}
